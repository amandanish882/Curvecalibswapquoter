"""
setup_project.py
================
One-click setup script for the Rates Curve + Pricing + Auto-Quoter project.

Usage:
    python setup_project.py          # Full setup (folders, deps, verification)
    python setup_project.py --check  # Only verify the environment
"""

import os
import sys
import subprocess
import importlib
from pathlib import Path

# ── Constants ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
ENV_FILE = PROJECT_ROOT / ".env"
REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.txt"

# Directories the project expects to exist
REQUIRED_DIRS = [
    DATA_DIR,
    PROJECT_ROOT / "shared",
    PROJECT_ROOT / "shared" / "cpp_kernel",
    PROJECT_ROOT / "shared" / "cpp_kernel" / "include",
    PROJECT_ROOT / "shared" / "cpp_kernel" / "bindings",
    PROJECT_ROOT / "module_a_curves",
    PROJECT_ROOT / "module_a_curves" / "tests",
    PROJECT_ROOT / "module_b_pricing",
    PROJECT_ROOT / "module_b_pricing" / "tests",
    PROJECT_ROOT / "module_c_quoter",
    PROJECT_ROOT / "module_c_quoter" / "tests",
]

# __init__.py files that must exist for package imports to work
INIT_FILES = [
    PROJECT_ROOT / "shared" / "__init__.py",
    PROJECT_ROOT / "module_a_curves" / "__init__.py",
    PROJECT_ROOT / "module_a_curves" / "tests" / "__init__.py",
    PROJECT_ROOT / "module_b_pricing" / "__init__.py",
    PROJECT_ROOT / "module_b_pricing" / "tests" / "__init__.py",
    PROJECT_ROOT / "module_c_quoter" / "__init__.py",
    PROJECT_ROOT / "module_c_quoter" / "tests" / "__init__.py",
]

# Core Python packages required (import-name → pip-name)
CORE_PACKAGES = {
    "numpy": "numpy",
    "scipy": "scipy",
    "pandas": "pandas",
    "matplotlib": "matplotlib",
    "seaborn": "seaborn",
    "requests": "requests",
    "fredapi": "fredapi",
    "yfinance": "yfinance",
    "pandas_datareader": "pandas-datareader",
    "sklearn": "scikit-learn",
    "xgboost": "xgboost",
    "pyarrow": "pyarrow",
}

OPTIONAL_PACKAGES = {
    "pybind11": "pybind11",
    "jupyter": "jupyter",
    "nbformat": "nbformat",
    "cmake": "cmake",
}


# ── Helpers ──────────────────────────────────────────────────────────────────
class Colors:
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    RESET = "\033[0m"


def ok(msg: str) -> None:
    print(f"  {Colors.GREEN}[OK]{Colors.RESET}  {msg}")


def warn(msg: str) -> None:
    print(f"  {Colors.YELLOW}[!!]{Colors.RESET}  {msg}")


def fail(msg: str) -> None:
    print(f"  {Colors.RED}[FAIL]{Colors.RESET}  {msg}")


def header(title: str) -> None:
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}{Colors.RESET}\n")


def check_package(import_name: str) -> bool:
    try:
        importlib.import_module(import_name)
        return True
    except ImportError:
        return False


# ── Step 1: Python version check ────────────────────────────────────────────
def check_python_version() -> bool:
    header("Step 1: Python Version Check")
    major, minor = sys.version_info[:2]
    version_str = f"{major}.{minor}.{sys.version_info[2]}"
    if major >= 3 and minor >= 10:
        ok(f"Python {version_str} (>= 3.10 required)")
        return True
    else:
        fail(f"Python {version_str} found, but >= 3.10 is required")
        return False


# ── Step 2: Create project directories ──────────────────────────────────────
def create_directories() -> None:
    header("Step 2: Create Project Directories")
    for d in REQUIRED_DIRS:
        if d.exists():
            ok(f"Directory exists: {d.relative_to(PROJECT_ROOT)}")
        else:
            d.mkdir(parents=True, exist_ok=True)
            warn(f"Created directory: {d.relative_to(PROJECT_ROOT)}")


# ── Step 3: Create __init__.py files ────────────────────────────────────────
def create_init_files() -> None:
    header("Step 3: Ensure __init__.py Files")
    for f in INIT_FILES:
        if f.exists():
            ok(f"Exists: {f.relative_to(PROJECT_ROOT)}")
        else:
            f.touch()
            warn(f"Created: {f.relative_to(PROJECT_ROOT)}")


# ── Step 4: Verify .env file ────────────────────────────────────────────────
def check_env_file() -> None:
    header("Step 4: Environment Configuration (.env)")
    if ENV_FILE.exists():
        content = ENV_FILE.read_text()
        if "FRED_API_KEY=" in content:
            key_value = ""
            for line in content.splitlines():
                if line.startswith("FRED_API_KEY="):
                    key_value = line.split("=", 1)[1].strip()
            if key_value:
                masked = key_value[:4] + "****" + key_value[-4:]
                ok(f".env file found with FRED_API_KEY={masked}")
            else:
                warn(".env file found but FRED_API_KEY is empty")
                warn("Set it to enable live FRED data fetching")
        else:
            warn(".env file exists but missing FRED_API_KEY")
            warn("Add: FRED_API_KEY=your_key_here")
    else:
        warn(".env file not found")
        warn("The project will fall back to the embedded data snapshot")
        warn("To enable live data, create .env with: FRED_API_KEY=your_key_here")


# ── Step 5: Install dependencies ────────────────────────────────────────────
def install_dependencies() -> bool:
    header("Step 5: Install Python Dependencies")
    if not REQUIREMENTS_FILE.exists():
        fail(f"requirements.txt not found at {REQUIREMENTS_FILE}")
        return False

    print(f"  Installing from {REQUIREMENTS_FILE.name} ...")
    print()
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(REQUIREMENTS_FILE)],
        capture_output=False,
    )
    print()
    if result.returncode == 0:
        ok("All dependencies installed successfully")
        return True
    else:
        fail("Some dependencies failed to install (see output above)")
        return False


# ── Step 6: Verify imports ──────────────────────────────────────────────────
def verify_imports() -> None:
    header("Step 6: Verify Package Imports")

    # Reload modules in case they were just installed
    importlib.invalidate_caches()

    print(f"  {Colors.BOLD}Core packages:{Colors.RESET}")
    all_ok = True
    for import_name, pip_name in CORE_PACKAGES.items():
        if check_package(import_name):
            ok(f"{pip_name}")
        else:
            fail(f"{pip_name}  (pip install {pip_name})")
            all_ok = False

    print(f"\n  {Colors.BOLD}Optional packages:{Colors.RESET}")
    for import_name, pip_name in OPTIONAL_PACKAGES.items():
        if check_package(import_name):
            ok(f"{pip_name}")
        else:
            warn(f"{pip_name} not installed (optional)")

    # Check C++ kernel
    print(f"\n  {Colors.BOLD}C++ pricing kernel (optional):{Colors.RESET}")
    if check_package("pricing_kernel"):
        ok("pricing_kernel (C++ acceleration available)")
    else:
        warn("pricing_kernel not built (pure Python fallback will be used)")
        warn("To build: cd shared/cpp_kernel && pip install .")

    if all_ok:
        print(f"\n  {Colors.GREEN}All core packages verified!{Colors.RESET}")
    else:
        print(f"\n  {Colors.RED}Some core packages are missing. "
              f"Run: pip install -r requirements.txt{Colors.RESET}")


# ── Step 7: Verify data snapshot ────────────────────────────────────────────
def check_data_snapshot() -> None:
    header("Step 7: Verify Data Snapshot")
    snapshot = DATA_DIR / "snapshot_2024-12-31.parquet"
    if snapshot.exists():
        size_kb = snapshot.stat().st_size / 1024
        ok(f"Market data snapshot found ({size_kb:.1f} KB)")
        # Try to read it
        if check_package("pandas") and check_package("pyarrow"):
            try:
                import pandas as pd
                df = pd.read_parquet(snapshot)
                ok(f"Snapshot readable: {len(df)} instruments, "
                   f"columns={list(df.columns)}")
            except Exception as e:
                warn(f"Snapshot exists but could not be read: {e}")
    else:
        warn("Market data snapshot not found at data/snapshot_2024-12-31.parquet")
        warn("The data loader will attempt to fetch from FRED API or cache")


# ── Step 8: Verify project modules ──────────────────────────────────────────
def verify_project_modules() -> None:
    header("Step 8: Verify Project Module Imports")

    # Add project root to path temporarily
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

    modules_to_check = [
        ("config", "Central configuration"),
        ("shared.date_utils", "Date utilities"),
        ("shared.plot_style", "Plot styling"),
        ("shared.data_cache", "Data cache"),
        ("module_a_curves.data_loader", "Data loader"),
        ("module_a_curves.curve_bootstrapper", "Curve bootstrapper"),
        ("module_a_curves.interpolation", "Interpolation"),
        ("module_a_curves.piecewise_forward", "Piecewise forward"),
        ("module_b_pricing.swap_pricer", "Swap pricer"),
        ("module_b_pricing.risk_analytics", "Risk analytics"),
        ("module_b_pricing.carry_rolldown", "Carry & rolldown"),
        ("module_b_pricing.scenario_engine", "Scenario engine"),
        ("module_c_quoter.rfq_generator", "RFQ generator"),
        ("module_c_quoter.win_probability", "Win probability model"),
        ("module_c_quoter.quote_optimizer", "Quote optimizer"),
        ("module_c_quoter.markout_pnl", "Markout P&L"),
    ]

    all_ok = True
    for module_name, description in modules_to_check:
        try:
            importlib.import_module(module_name)
            ok(f"{description} ({module_name})")
        except Exception as e:
            fail(f"{description} ({module_name}): {e}")
            all_ok = False

    if all_ok:
        print(f"\n  {Colors.GREEN}All project modules import successfully!{Colors.RESET}")
    else:
        print(f"\n  {Colors.RED}Some modules failed to import. "
              f"Check the errors above.{Colors.RESET}")


# ── Step 9: Run tests ───────────────────────────────────────────────────────
def run_tests() -> None:
    header("Step 9: Run Unit Tests")
    test_dirs = [
        PROJECT_ROOT / "module_a_curves" / "tests",
        PROJECT_ROOT / "module_b_pricing" / "tests",
        PROJECT_ROOT / "module_c_quoter" / "tests",
    ]

    existing = [str(d) for d in test_dirs if d.exists()]
    if not existing:
        warn("No test directories found")
        return

    if not check_package("pytest"):
        warn("pytest not installed, skipping tests (pip install pytest)")
        return

    print("  Running pytest ...\n")
    result = subprocess.run(
        [sys.executable, "-m", "pytest"] + existing + ["-v", "--tb=short"],
        cwd=str(PROJECT_ROOT),
    )
    print()
    if result.returncode == 0:
        ok("All tests passed!")
    else:
        warn(f"Some tests failed (exit code {result.returncode})")


# ── Summary ──────────────────────────────────────────────────────────────────
def print_summary() -> None:
    header("Setup Complete!")
    print(f"""  {Colors.BOLD}Quick-start commands:{Colors.RESET}

  Run the full demo:
    python run_full_demo.py

  Run unit tests:
    python -m pytest module_a_curves/tests module_b_pricing/tests module_c_quoter/tests -v

  Launch Jupyter notebooks:
    jupyter notebook

  Build C++ kernel (optional):
    cd shared/cpp_kernel && pip install .

  {Colors.BOLD}Project structure:{Colors.RESET}
    module_a_curves/   - Rates curve construction
    module_b_pricing/  - Swap pricing & risk analytics
    module_c_quoter/   - ML-driven auto-quoter
    shared/            - Shared utilities & C++ kernel
    data/              - Market data snapshots
""")


# ── Main ─────────────────────────────────────────────────────────────────────
def main() -> None:
    check_only = "--check" in sys.argv

    print(f"\n{Colors.BOLD}{Colors.CYAN}")
    print("  ╔══════════════════════════════════════════════════════╗")
    print("  ║   Rates Curve + Pricing + Auto-Quoter               ║")
    print("  ║   Project Setup Script                               ║")
    print("  ╚══════════════════════════════════════════════════════╝")
    print(f"{Colors.RESET}")
    print(f"  Project root: {PROJECT_ROOT}\n")

    # Step 1: Python version
    if not check_python_version():
        print(f"\n  {Colors.RED}Please install Python 3.10 or later.{Colors.RESET}")
        sys.exit(1)

    if check_only:
        # Verification-only mode
        check_env_file()
        verify_imports()
        check_data_snapshot()
        verify_project_modules()
        print_summary()
        return

    # Full setup
    create_directories()
    create_init_files()
    check_env_file()
    install_dependencies()
    verify_imports()
    check_data_snapshot()
    verify_project_modules()
    run_tests()
    print_summary()


if __name__ == "__main__":
    main()
