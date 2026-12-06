import sqlalchemy as sa
from flask_migrate import upgrade

from app import create_app
from app.extensions import db
from app.models import CreditApplication

from .conftest import TEST_SECRET
from .samples import SAMPLE


def fresh_app(tmp_path):
    return create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'mig.db'}",
            "JWT_SECRET_KEY": TEST_SECRET,
            "SECRET_KEY": TEST_SECRET,
            "RATELIMIT_ENABLED": False,
        }
    )


def test_migrations_build_exactly_the_schema_the_models_expect(tmp_path):
    app = fresh_app(tmp_path)
    with app.app_context():
        upgrade()
        columns = {c["name"]: c for c in sa.inspect(db.engine).get_columns("credit_applications")}
        assert set(columns) == {c.name for c in CreditApplication.__table__.columns}
        for sensitive in ("age", "personal_status", "foreign_worker"):
            assert columns[sensitive]["nullable"] is True
        for removed in ("loan_amount", "emi", "interest_rate", "lr_confidence", "rf_confidence"):
            assert removed not in columns


def test_upgrading_an_existing_database_keeps_its_rows(tmp_path):
    app = fresh_app(tmp_path)
    with app.app_context():
        upgrade(revision="76bb11dbd835")  # the schema deployed before this change
        old = {
            **SAMPLE,
            "user_id": 1,
            "loan_amount": 3000.0,
            "emi": 0.0,
            "interest_rate": 0.0,
            "lr_decision": "approved",
            "lr_confidence": 0.7,
            "rf_decision": "rejected",
            "rf_confidence": 0.6,
            "final_decision": "rejected",
            "consensus": False,
            "created_at": "2026-01-01 00:00:00",
        }
        columns = ", ".join(old)
        marks = ", ".join(f":{k}" for k in old)
        with db.engine.begin() as conn:
            conn.execute(
                sa.text(
                    "INSERT INTO user (id, name, email, password_hash, created_at) VALUES (1, 'A', 'a@b.co', 'x', '2026-01-01 00:00:00')"
                )
            )
            conn.execute(sa.text(f"INSERT INTO credit_applications ({columns}) VALUES ({marks})"), old)  # noqa: S608 - fixed test data

        upgrade()

        row = db.session.get(CreditApplication, 1)
        assert row is not None
        assert row.final_decision == "rejected"
        assert row.credit_amount == 3000
        assert row.age == 35
