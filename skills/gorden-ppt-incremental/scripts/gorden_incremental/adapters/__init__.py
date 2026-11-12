"""Native host adapters for gorden-ppt-incremental."""

from .wps import (
    WPSAdapter,
    WPSAdapterError,
    WPSProtocolError,
    WPSProtocolNotVerifiedError,
    WPSSecurityError,
    WPSSourceMutationError,
    doctor_wps,
    validate_patch,
)
from .wps_addin import (
    WPSAddinFallbackAdapter,
    WPSAddinFallbackError,
    WPSAddinProtocolError,
    WPSAddinRegistrationPermissionRequired,
    WPSAddinSecurityError,
)

__all__ = [
    "WPSAdapter",
    "WPSAdapterError",
    "WPSProtocolError",
    "WPSProtocolNotVerifiedError",
    "WPSSecurityError",
    "WPSSourceMutationError",
    "doctor_wps",
    "validate_patch",
    "WPSAddinFallbackAdapter",
    "WPSAddinFallbackError",
    "WPSAddinProtocolError",
    "WPSAddinRegistrationPermissionRequired",
    "WPSAddinSecurityError",
]
