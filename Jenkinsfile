pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 30, unit: 'MINUTES')
    }

    environment {
        IMAGE_NAME = 'mumbai-local-assistant'
    }

    stages {
        stage('Test') {
            steps {
                script {
                    // Checked in order: Jenkins global PYTHON_EXE, then common install folders.
                    def candidates = []
                    if (env.PYTHON_EXE) {
                        candidates << env.PYTHON_EXE
                    }
                    candidates << 'C:\\Python312\\python.exe'
                    candidates << 'C:\\Program Files\\Python312\\python.exe'

                    def python = null
                    for (p in candidates) {
                        if (fileExists(p)) {
                            python = p
                            break
                        }
                    }
                    if (python == null) {
                        error 'Python 3.12 not found. Install it for all users at C:\\Python312, or set PYTHON_EXE in Manage Jenkins > System > Global properties.'
                    }
                    env.PY = python
                    echo "Using Python: ${env.PY}"
                }
                bat "\"${env.PY}\" -m venv .venv"
                bat ".venv\\Scripts\\python.exe -m pip install -q -r requirements.txt -r requirements-dev.txt"
                bat ".venv\\Scripts\\python.exe -m pytest -q --junitxml=test-results.xml"
            }
        }

        stage('Build Image') {
            steps {
                bat "docker build -t ${IMAGE_NAME}:${BUILD_NUMBER} -t ${IMAGE_NAME}:latest ."
            }
        }

        stage('Deploy') {
            when { branch 'main' }
            steps {
                withCredentials([file(credentialsId: 'mumbai-env-file', variable: 'ENV_FILE')]) {
                    bat 'copy /Y "%ENV_FILE%" .env'
                    bat 'docker compose up -d --build'
                }
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'test-results.xml'
            cleanWs()
        }
    }
}
