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
                bat '''
                    py -3.12 -m venv .venv
                    .venv\\Scripts\\python.exe -m pip install -q -r requirements.txt -r requirements-dev.txt
                    .venv\\Scripts\\python.exe -m pytest -q --junitxml=test-results.xml
                '''
            }
        }

        stage('Build Image') {
            steps {
                bat "docker build -t ${IMAGE_NAME}:%BUILD_NUMBER% -t ${IMAGE_NAME}:latest ."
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
