"""CLI entry point to seed the synthetic Dubai catalog into the configured database."""

from app.db.seed_dubai import seed_synthetic_dubai_catalog
from app.db.session import SessionLocal


def main() -> None:
    with SessionLocal() as db:
        result = seed_synthetic_dubai_catalog(db)
        print(f"Synthetic Dubai catalog seeded: {result}")


if __name__ == "__main__":
    main()
