"""Database ORM models — import all so SQLModel metadata is fully populated."""
from .user import User
from .auth_provider import AuthProvider, ProviderType
from .deal import Deal, DealStatus
from .deal_verdict import DealVerdict
from .analysis_snapshot import AnalysisSnapshot
from .activity_event import ActivityEvent, ActivityEventType
from .deal_scenario import DealScenario
from .report import Report
from .deal_task import DealTask
from .refresh_token import RefreshToken
from .wizard_create_operation import WizardCreateOperation
from .user_criteria_defaults import UserCriteriaDefaults

from .deal_actuals import DealActuals, DealActualMonth
from .attachment import Attachment
from .inspection import InspectionChecklist, InspectionItem
from .property import Property
from .unit import Unit
from .listing import Listing, ListingRentChange
from .lease import Lease, LeaseRentChange

__all__ = [
    "User",
    "AuthProvider",
    "ProviderType",
    "Deal",
    "DealStatus",
    "DealVerdict",
    "AnalysisSnapshot",
    "ActivityEvent",
    "ActivityEventType",
    "DealScenario",
    "Report",
    "DealTask",
    "RefreshToken",
    "WizardCreateOperation",
    "UserCriteriaDefaults",

    "DealActuals",
    "DealActualMonth",
    "Attachment",
    "InspectionChecklist",
    "InspectionItem",
    "Property",
    "Unit",
    "Listing",
    "ListingRentChange",
    "Lease",
    "LeaseRentChange",
]
