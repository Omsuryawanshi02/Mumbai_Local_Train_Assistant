
import logging
import os

logger = logging.getLogger(__name__)

def setup_tracing(app):
    endpoint = os.getenv("OTLP_TRACES_ENDPOINT")
    if not endpoint:
        return

    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
        OTLPSpanExporter
    )
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    resource = Resource.create({
        "service.name": "mumbai-local-train-assistant"
    })

    provider = TracerProvider(resource=resource)

    exporter = OTLPSpanExporter(endpoint=endpoint)
    provider.add_span_processor(BatchSpanProcessor(exporter))

    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app)

    logger.info("OpenTelemetry tracing enabled")
