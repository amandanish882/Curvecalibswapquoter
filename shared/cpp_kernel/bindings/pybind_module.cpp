/**
 * pybind11 bindings for the pricing_kernel C++ library.
 *
 * Exposes CurveInstrument, DiscountCurve, bootstrap_curve, validate_curve,
 * SwapSpec, and SwapPricer to Python under the module name "pricing_kernel".
 */

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include "../include/curve_engine.h"
#include "../include/swap_pricer.h"

namespace py = pybind11;

PYBIND11_MODULE(pricing_kernel, m) {
    m.doc() = "C++ pricing kernel for rates curve construction and swap pricing";

    // -----------------------------------------------------------------------
    // CurveInstrument
    // -----------------------------------------------------------------------
    py::class_<pricing_kernel::CurveInstrument>(m, "CurveInstrument",
        "Market instrument used in curve construction (deposit or swap).")
        .def(py::init<int, double, double, int, int>(),
             py::arg("instrument_type") = 0,
             py::arg("maturity_years") = 0.0,
             py::arg("rate") = 0.0,
             py::arg("day_count") = 0,
             py::arg("payment_frequency") = 2,
             "Construct a CurveInstrument.\n\n"
             "  instrument_type: 0=deposit, 1=swap\n"
             "  maturity_years:  tenor in years\n"
             "  rate:            market quote (decimal, e.g. 0.05 = 5%)\n"
             "  day_count:       0=ACT/360, 1=ACT/365, 2=30/360\n"
             "  payment_frequency: payments per year (for swaps)")
        .def(py::init<>(), "Default constructor.")
        .def_readwrite("instrument_type", &pricing_kernel::CurveInstrument::instrument_type,
                       "Instrument type: 0=deposit, 1=swap")
        .def_readwrite("maturity_years", &pricing_kernel::CurveInstrument::maturity_years,
                       "Tenor in years")
        .def_readwrite("rate", &pricing_kernel::CurveInstrument::rate,
                       "Market quote as decimal (e.g. 0.05 = 5%)")
        .def_readwrite("day_count", &pricing_kernel::CurveInstrument::day_count,
                       "Day count convention: 0=ACT/360, 1=ACT/365, 2=30/360")
        .def_readwrite("payment_frequency", &pricing_kernel::CurveInstrument::payment_frequency,
                       "Payments per year (for swaps)")
        .def("__repr__", [](const pricing_kernel::CurveInstrument& inst) {
            std::string type_str = (inst.instrument_type == 0) ? "deposit" : "swap";
            return "CurveInstrument(" + type_str +
                   ", mat=" + std::to_string(inst.maturity_years) +
                   ", rate=" + std::to_string(inst.rate) + ")";
        });

    // -----------------------------------------------------------------------
    // DiscountCurve
    // -----------------------------------------------------------------------
    py::class_<pricing_kernel::DiscountCurve>(m, "DiscountCurve",
        "Discount factor curve with log-linear interpolation.")
        .def(py::init<const std::vector<double>&, const std::vector<double>&>(),
             py::arg("times"), py::arg("discount_factors"),
             "Construct a DiscountCurve from vectors of times and discount factors.")
        .def(py::init<>(), "Default constructor (empty curve).")
        .def("df", &pricing_kernel::DiscountCurve::df,
             py::arg("t"),
             "Interpolated discount factor at time t.")
        .def("zero_rate", &pricing_kernel::DiscountCurve::zero_rate,
             py::arg("t"),
             "Continuously compounded zero rate at time t.")
        .def("forward_rate", &pricing_kernel::DiscountCurve::forward_rate,
             py::arg("t1"), py::arg("t2"),
             "Forward rate between times t1 and t2.")
        .def("par_rate", &pricing_kernel::DiscountCurve::par_rate,
             py::arg("maturity"), py::arg("frequency") = 2,
             "Par swap rate for a given maturity and payment frequency.")
        .def("times", &pricing_kernel::DiscountCurve::times,
             "Vector of curve node times.")
        .def("discount_factors", &pricing_kernel::DiscountCurve::discount_factors,
             "Vector of discount factors at curve nodes.")
        .def("size", &pricing_kernel::DiscountCurve::size,
             "Number of curve nodes.")
        .def("__repr__", [](const pricing_kernel::DiscountCurve& curve) {
            return "DiscountCurve(size=" + std::to_string(curve.size()) + ")";
        });

    // -----------------------------------------------------------------------
    // Free functions: bootstrap_curve, validate_curve
    // -----------------------------------------------------------------------
    m.def("bootstrap_curve", &pricing_kernel::bootstrap_curve,
          py::arg("instruments"),
          "Bootstrap a discount curve from a list of market instruments.\n\n"
          "Instruments are sorted by maturity internally. Deposits are\n"
          "converted directly; swaps are bootstrapped iteratively.");

    m.def("validate_curve", &pricing_kernel::validate_curve,
          py::arg("curve"), py::arg("instruments"),
          "Validate a bootstrapped curve against its input instruments.\n\n"
          "Returns a list of repricing errors in basis points.");

    // -----------------------------------------------------------------------
    // SwapSpec
    // -----------------------------------------------------------------------
    py::class_<pricing_kernel::SwapSpec>(m, "SwapSpec",
        "Specification for a vanilla fixed-vs-float interest rate swap.\n\n"
        "Direction: 0 = receive_fixed, 1 = pay_fixed.\n"
        "Also accepts strings 'receive_fixed' / 'pay_fixed' in the constructor.")
        .def(py::init([](double notional, double fixed_rate, double maturity_years,
                         int fixed_frequency, int float_frequency,
                         int fixed_daycount, int float_daycount,
                         const std::string& direction) {
                 auto s = new pricing_kernel::SwapSpec();
                 s->notional = notional;
                 s->fixed_rate = fixed_rate;
                 s->maturity_years = maturity_years;
                 s->fixed_frequency = fixed_frequency;
                 s->float_frequency = float_frequency;
                 s->fixed_daycount = fixed_daycount;
                 s->float_daycount = float_daycount;
                 s->direction = (direction == "pay_fixed") ? 1 : 0;
                 return s;
             }),
             py::arg("notional") = 1000000.0,
             py::arg("fixed_rate") = 0.0,
             py::arg("maturity_years") = 1.0,
             py::arg("fixed_frequency") = 2,
             py::arg("float_frequency") = 4,
             py::arg("fixed_daycount") = 2,
             py::arg("float_daycount") = 0,
             py::arg("direction") = "receive_fixed",
             "Construct a SwapSpec with all parameters.")
        .def(py::init<>(), "Default constructor.")
        .def_readwrite("notional", &pricing_kernel::SwapSpec::notional,
                       "Trade notional in currency units")
        .def_readwrite("fixed_rate", &pricing_kernel::SwapSpec::fixed_rate,
                       "Fixed coupon rate as decimal (e.g. 0.04 = 4%)")
        .def_readwrite("maturity_years", &pricing_kernel::SwapSpec::maturity_years,
                       "Swap maturity in years")
        .def_readwrite("fixed_frequency", &pricing_kernel::SwapSpec::fixed_frequency,
                       "Fixed-leg payments per year")
        .def_readwrite("float_frequency", &pricing_kernel::SwapSpec::float_frequency,
                       "Floating-leg payments per year")
        .def_readwrite("fixed_daycount", &pricing_kernel::SwapSpec::fixed_daycount,
                       "Day count for fixed leg: 0=ACT/360, 1=ACT/365, 2=30/360")
        .def_readwrite("float_daycount", &pricing_kernel::SwapSpec::float_daycount,
                       "Day count for float leg: 0=ACT/360, 1=ACT/365, 2=30/360")
        .def_readwrite("direction", &pricing_kernel::SwapSpec::direction,
                       "Trade direction: 0=receive_fixed, 1=pay_fixed")
        .def("__repr__", [](const pricing_kernel::SwapSpec& s) {
            std::string dir = (s.direction == 0) ? "RCV" : "PAY";
            return "SwapSpec(" + dir +
                   " " + std::to_string(s.fixed_rate * 100.0).substr(0, 6) + "%" +
                   " " + std::to_string(s.maturity_years) + "Y" +
                   ", N=" + std::to_string(static_cast<long long>(s.notional)) + ")";
        });

    // -----------------------------------------------------------------------
    // SwapPricer
    // -----------------------------------------------------------------------
    py::class_<pricing_kernel::SwapPricer>(m, "SwapPricer",
        "Prices vanilla interest rate swaps using a discount factor curve.")
        .def(py::init<const pricing_kernel::DiscountCurve&>(),
             py::arg("curve"),
             "Construct a SwapPricer with the given discount curve.")
        .def("price", &pricing_kernel::SwapPricer::price,
             py::arg("swap"),
             "Compute the net present value (NPV) of a swap.")
        .def("fixed_leg_pv", &pricing_kernel::SwapPricer::fixed_leg_pv,
             py::arg("swap"),
             "Present value of the fixed leg.")
        .def("float_leg_pv", &pricing_kernel::SwapPricer::float_leg_pv,
             py::arg("swap"),
             "Present value of the floating leg.")
        .def("par_rate", &pricing_kernel::SwapPricer::par_rate,
             py::arg("maturity"), py::arg("frequency") = 2,
             "Compute the par swap rate for a given maturity.")
        .def("dv01", &pricing_kernel::SwapPricer::dv01,
             py::arg("swap"), py::arg("bump_bps") = 1.0,
             "DV01: dollar value of a 1bp parallel shift in the curve.")
        .def("key_rate_dv01", &pricing_kernel::SwapPricer::key_rate_dv01,
             py::arg("swap"), py::arg("instruments"), py::arg("bump_bps") = 1.0,
             "Key-rate DV01: sensitivity to individual instrument bumps.")
        .def("price_batch", &pricing_kernel::SwapPricer::price_batch,
             py::arg("swaps"),
             "Price a batch of swaps, returning a vector of NPVs.")
        .def("__repr__", [](const pricing_kernel::SwapPricer&) {
            return "SwapPricer(...)";
        });
}
