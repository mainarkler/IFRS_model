from decimal import Decimal
from core.financial_models import FinancialFact
from core.project_store import ProjectStore


def test_project_and_fact_round_trip(tmp_path):
    store = ProjectStore(tmp_path / "project.sqlite")
    project_id = store.create_project("Test project", "Issuer")
    fact = FinancialFact(metric="revenue", value=Decimal("125"),
                         currency="RUB", source_unit="million",
                         multiplier=Decimal("1000000"), page=3,
                         source_text="Выручка 125", status="approved")
    fact.normalize()
    fact_id = store.save_fact(project_id, fact)
    rows = store.facts(project_id)
    assert rows[0]["id"] == fact_id
    assert rows[0]["normalized_value"] == "125000000"
