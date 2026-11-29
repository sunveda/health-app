"""Emit the debug clients' shared, Japanese synthetic expense samples."""
import json

from eligibility import SYNTHETIC_RULES_VERSION
from expense_review import DISPOSITION_LABELS, REASON_LABELS, STATUS_LABELS
from fixtures import load_fixture_document, preview_case


def catalog():
    cases = []
    for case in load_fixture_document()["cases"]:
        preview = preview_case(case)
        preview["titleJa"] = case["titleJa"]
        preview["statusJa"] = STATUS_LABELS[preview["calculationStatus"]]
        for line in preview["lines"]:
            line["dispositionJa"] = DISPOSITION_LABELS[line["disposition"]]
            line["reasonJa"] = REASON_LABELS.get(line["reviewReason"])
        cases.append(preview)
    return {"rulesVersion": SYNTHETIC_RULES_VERSION, "cases": cases}


if __name__ == "__main__":
    print(json.dumps(catalog(), ensure_ascii=False, indent=2))
