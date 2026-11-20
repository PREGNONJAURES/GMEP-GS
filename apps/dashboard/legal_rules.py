from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from rest_framework.exceptions import ValidationError

MONEY = Decimal("0.01")


def _decimal(value, field):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError({field: "Une valeur numérique valide est requise."}) from None
    if not number.is_finite():
        raise ValidationError({field: "La valeur doit être finie."})
    return number


def _validate_components(config, field):
    if not isinstance(config, list):
        raise ValidationError({field: "Une liste de cotisations est requise."})
    for index, component in enumerate(config):
        if not isinstance(component, dict) or not isinstance(component.get("name"), str):
            raise ValidationError({field: f"La cotisation {index + 1} doit avoir un nom."})
        rate = _decimal(component.get("rate"), field)
        if rate < 0 or rate > 1:
            raise ValidationError({field: "Les taux doivent être des fractions entre 0 et 1."})
        cap = component.get("cap")
        if cap is not None and _decimal(cap, field) < 0:
            raise ValidationError({field: "Les plafonds ne peuvent être négatifs."})
        if component.get("base", "gross") != "gross":
            raise ValidationError({field: "Seule l’assiette brute est actuellement supportée."})


def validate_payroll_rules(rules):
    if not isinstance(rules, dict):
        raise ValidationError({"payroll_rules": "Un objet JSON est requis."})
    for field in ("employee_contributions", "employer_contributions"):
        _validate_components(rules.get(field), field)

    brackets = rules.get("income_tax_brackets")
    if not isinstance(brackets, list) or not brackets:
        raise ValidationError(
            {"income_tax_brackets": "Définissez au moins une tranche d’impôt."}
        )
    previous_limit = Decimal("0")
    unlimited_seen = False
    for index, bracket in enumerate(brackets):
        if not isinstance(bracket, dict):
            raise ValidationError({"income_tax_brackets": "Format de tranche invalide."})
        rate = _decimal(bracket.get("rate"), "income_tax_brackets")
        if rate < 0 or rate > 1:
            raise ValidationError({"income_tax_brackets": "Les taux doivent être entre 0 et 1."})
        limit = bracket.get("up_to")
        if limit is None:
            if index != len(brackets) - 1:
                raise ValidationError(
                    {"income_tax_brackets": "La tranche sans plafond doit être la dernière."}
                )
            unlimited_seen = True
        else:
            limit = _decimal(limit, "income_tax_brackets")
            if limit <= previous_limit:
                raise ValidationError(
                    {"income_tax_brackets": "Les plafonds doivent être strictement croissants."}
                )
            previous_limit = limit
    if not unlimited_seen:
        raise ValidationError(
            {"income_tax_brackets": "Ajoutez une tranche finale avec up_to à null."}
        )
    allowance = _decimal(rules.get("tax_free_allowance", "0"), "tax_free_allowance")
    if allowance < 0:
        raise ValidationError({"tax_free_allowance": "L’abattement ne peut être négatif."})


def validate_tax_rules(rules):
    if not isinstance(rules, dict):
        raise ValidationError({"tax_rules": "Un objet JSON est requis."})
    for tax_type, config in rules.items():
        if not isinstance(tax_type, str) or not tax_type.strip() or not isinstance(config, dict):
            raise ValidationError({"tax_rules": "Chaque taxe doit avoir un code et un objet de règles."})
        if config.get("method") != "percentage":
            raise ValidationError({"tax_rules": f"La taxe {tax_type} doit utiliser method=percentage."})
        rate = _decimal(config.get("rate"), f"tax_rules.{tax_type}.rate")
        if rate < 0 or rate > 1:
            raise ValidationError({"tax_rules": "Les taux de taxe doivent être entre 0 et 1."})


def _calculate_components(gross, components):
    total = Decimal("0")
    breakdown = []
    for component in components:
        rate = _decimal(component["rate"], "rate")
        base = gross
        if component.get("cap") is not None:
            base = min(base, _decimal(component["cap"], "cap"))
        amount = (base * rate).quantize(MONEY, rounding=ROUND_HALF_UP)
        total += amount
        breakdown.append({"name": component["name"], "base": base, "rate": rate, "amount": amount})
    return total, breakdown


def calculate_payroll(gross, rules):
    validate_payroll_rules(rules)
    gross = _decimal(gross, "gross")
    if gross < 0:
        raise ValidationError({"gross": "Le salaire brut ne peut être négatif."})
    taxable = max(
        Decimal("0"),
        gross - _decimal(rules.get("tax_free_allowance", "0"), "tax_free_allowance"),
    )
    lower = Decimal("0")
    income_tax = Decimal("0")
    brackets_used = []
    for bracket in rules["income_tax_brackets"]:
        upper = _decimal(bracket["up_to"], "up_to") if bracket.get("up_to") is not None else taxable
        slice_amount = max(Decimal("0"), min(taxable, upper) - lower)
        tax = (slice_amount * _decimal(bracket["rate"], "rate")).quantize(
            MONEY, rounding=ROUND_HALF_UP
        )
        income_tax += tax
        brackets_used.append({"base": slice_amount, "rate": bracket["rate"], "tax": tax})
        if taxable <= upper:
            break
        lower = upper

    employee_total, employee_components = _calculate_components(
        gross, rules["employee_contributions"]
    )
    employer_total, employer_components = _calculate_components(
        gross, rules["employer_contributions"]
    )
    return {
        "income_tax": income_tax,
        "employee_contributions": employee_total,
        "employer_contributions": employer_total,
        "employee_contribution_details": employee_components,
        "employer_contribution_details": employer_components,
        "income_tax_details": brackets_used,
    }


def calculate_tax(taxable_base, recoverable_tax, tax_config):
    taxable_base = _decimal(taxable_base, "taxable_base")
    recoverable_tax = _decimal(recoverable_tax, "recoverable_tax")
    if taxable_base < 0 or recoverable_tax < 0:
        raise ValidationError("L’assiette et les taxes déductibles doivent être positives ou nulles.")
    if not isinstance(tax_config, dict) or tax_config.get("method") != "percentage":
        raise ValidationError("Aucune règle de calcul applicable n’est configurée.")
    rate = _decimal(tax_config.get("rate"), "rate")
    if rate < 0 or rate > 1:
        raise ValidationError("Le taux fiscal doit être compris entre 0 et 1.")
    tax_before_credits = (taxable_base * rate).quantize(MONEY, rounding=ROUND_HALF_UP)
    return {
        "rate": rate,
        "tax_before_credits": tax_before_credits,
        "amount_due": max(Decimal("0"), tax_before_credits - recoverable_tax),
    }
