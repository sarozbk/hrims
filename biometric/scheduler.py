"""Scheduled biometric-device polling jobs."""

from horilla.scheduling import register_job

from .views import poll_biometric_devices


register_job(
    poll_biometric_devices,
    "interval",
    job_id="biometric.poll_devices",
    minutes=1,
)
