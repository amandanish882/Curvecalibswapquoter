"""Module B: Instrument Pricing + Risk Analytics."""

from .swap_pricer import SwapPricer, SwapSpec

try:
    from .risk_analytics import RiskAnalytics
except ImportError:
    pass

try:
    from .carry_rolldown import CarryRolldownCalculator
except ImportError:
    pass

try:
    from .scenario_engine import ScenarioEngine
except ImportError:
    pass
