"""
Math validator service — validates mathematical steps using SymPy.
Checks algebraic equivalence, equality preservation, and equation consistency.
"""

import re
import logging
from typing import Optional, Tuple, Set
import sympy
from sympy import symbols, Eq, solve, simplify
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
    convert_xor,
)

from app.models.schemas import (
    StepPlanResponse,
    ValidationReport,
    StepValidation,
    ValidationStatus,
)

logger = logging.getLogger(__name__)

TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


def _clean_math_string(text: str) -> str:
    """Normalize string for SymPy parsing."""
    s = text.strip()
    # Replace unicode operators
    s = s.replace("×", "*").replace("÷", "/").replace("−", "-")
    # Replace fractions written like 2x / 2 into (2x)/2
    s = re.sub(r"(\w+)\s*/\s*(\w+)", r"(\1)/\2", s)
    return s


def _parse_equation(raw_str: str) -> Optional[Tuple[sympy.Expr, sympy.Expr]]:
    """Parse a string like '2x + 5 = 15' into (lhs, rhs) SymPy expressions."""
    cleaned = _clean_math_string(raw_str)
    if "=" not in cleaned:
        return None

    parts = cleaned.split("=")
    if len(parts) != 2:
        return None

    lhs_str, rhs_str = parts[0].strip(), parts[1].strip()
    if not lhs_str or not rhs_str:
        return None

    try:
        lhs = parse_expr(lhs_str, transformations=TRANSFORMATIONS)
        rhs = parse_expr(rhs_str, transformations=TRANSFORMATIONS)
        return (lhs, rhs)
    except Exception:
        return None


def _get_equation_solutions(lhs: sympy.Expr, rhs: sympy.Expr) -> Set[str]:
    """Find the solution set for the single-variable equation."""
    try:
        eq = Eq(lhs, rhs)
        free_syms = list(eq.free_symbols)
        if not free_syms:
            # Pure arithmetic like 10 = 10 or 10 = 12
            is_equal = bool(simplify(lhs - rhs) == 0)
            return {"ARITHMETIC_TRUE"} if is_equal else {"ARITHMETIC_FALSE"}

        var = free_syms[0]
        sols = solve(eq, var)
        return {str(simplify(s)) for s in sols}
    except Exception:
        return set()


async def validate_steps(step_plan: StepPlanResponse) -> ValidationReport:
    """
    Validates each step in the step plan using SymPy.
    - Preserves teacher source-of-truth.
    - Checks algebraic equivalence across transformations.
    - Flags unparseable or incorrect operations for review.
    """
    validations = []
    prev_solutions: Optional[Set[str]] = None
    overall_valid = True
    warnings = []
    math_steps_found = 0

    for step in step_plan.steps:
        content = step.content.strip()

        # Check if the step is an equation
        eq_parts = _parse_equation(content)

        if eq_parts is None:
            # Not an equation (e.g. highlight, shape, diagram, or explanatory label)
            is_likely_math = bool(re.search(r"[\d+\-*/=xXyYzZ]", content)) and step.action == "write_equation"

            if is_likely_math:
                validations.append(
                    StepValidation(
                        step=step.step,
                        expression=content,
                        status=ValidationStatus.NEEDS_REVIEW,
                        equivalent_to_previous=None,
                        error="Complex or non-standard notation — requires human review",
                        manual_review_required=True,
                    )
                )
                warnings.append(f"Step {step.step}: Could not strictly parse mathematical notation '{content}'.")
            else:
                validations.append(
                    StepValidation(
                        step=step.step,
                        expression=content,
                        status=ValidationStatus.NOT_APPLICABLE,
                        equivalent_to_previous=None,
                        error=None,
                        manual_review_required=False,
                    )
                )
            continue

        # Mathematical equation parsed successfully
        math_steps_found += 1
        lhs, rhs = eq_parts
        current_solutions = _get_equation_solutions(lhs, rhs)

        if "ARITHMETIC_FALSE" in current_solutions:
            overall_valid = False
            validations.append(
                StepValidation(
                    step=step.step,
                    expression=content,
                    status=ValidationStatus.INVALID,
                    equivalent_to_previous=False,
                    error=f"Arithmetic equation does not balance: {lhs} != {rhs}",
                    manual_review_required=True,
                )
            )
            continue

        equiv_prev: Optional[bool] = None
        status = ValidationStatus.VALID
        err_msg: Optional[str] = None

        if prev_solutions is not None and current_solutions:
            # Check if this step preserves the solution set from previous step
            if "ARITHMETIC_TRUE" in current_solutions:
                equiv_prev = True
            elif current_solutions == prev_solutions:
                equiv_prev = True
            else:
                equiv_prev = False
                status = ValidationStatus.INVALID
                err_msg = (
                    f"Equation solution changed from {prev_solutions} to {current_solutions}. "
                    "Transformation violated equality."
                )
                overall_valid = False

        if current_solutions and "ARITHMETIC_TRUE" not in current_solutions:
            prev_solutions = current_solutions

        validations.append(
            StepValidation(
                step=step.step,
                expression=content,
                status=status,
                equivalent_to_previous=equiv_prev,
                error=err_msg,
                manual_review_required=(status != ValidationStatus.VALID),
            )
        )

    is_math = math_steps_found > 0

    return ValidationReport(
        session_id=step_plan.session_id,
        is_math_subject=is_math,
        overall_valid=overall_valid,
        validations=validations,
        warnings=warnings,
    )
