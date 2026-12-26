import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples"


def generate_excel() -> None:
    """Generate a synthetic healthcare budget dataset."""

    columns = [
        "Código",
        "Proyecto",
        "Región",
        "Año",
        "Sector",
        "Subsector",
        "Presupuesto",
        "Ejecutado",
        "Moneda",
    ]

    records = [
        [
            "H001",
            "Rural clinics",
            "North",
            2025,
            "Health",
            "Infrastructure",
            450000,
            280000,
            "USD",
        ],
        [
            "H002",
            "Vaccination programme",
            "Central",
            2025,
            "Health",
            "Prevention",
            180000,
            125000,
            "USD",
        ],
        [
            "H003",
            "Medical equipment",
            "South",
            2025,
            "Health",
            "Equipment",
            320000,
            210000,
            "USD",
        ],
        [
            "H004",
            "Emergency services",
            "East",
            2025,
            "Health",
            "Services",
            -50000,
            20000,
            "USD",
        ],
    ]

    dataframe = pd.DataFrame(records, columns=columns)

    path = SAMPLES / "budget_health.xlsx"

    dataframe.to_excel(
        path,
        sheet_name="Budget",
        index=False,
        engine="openpyxl",
    )

    print(f"Excel source created: {path.name}")


def generate_sqlite() -> None:
    """Generate a synthetic transportation budget database."""

    path = SAMPLES / "budget_transport.sqlite"

    records = [
        (
            "T001",
            "Bridge reconstruction",
            "North",
            2025,
            "Transport",
            "Infrastructure",
            850000,
            620000,
            "USD",
        ),
        (
            "T002",
            "Public bus modernization",
            "Central",
            2025,
            "Transport",
            "Equipment",
            420000,
            310000,
            "USD",
        ),
        (
            "T003",
            "Rural road maintenance",
            "South",
            2025,
            "Transport",
            "Maintenance",
            230000,
            150000,
            "USD",
        ),
        (
            "T004",
            "Railway expansion",
            "East",
            2025,
            "Transport",
            "Infrastructure",
            600000,
            300000,
            "INVALID",
        ),
    ]

    connection = sqlite3.connect(path)

    try:
        # Rebuild only the synthetic demonstration table.
        connection.execute("DROP TABLE IF EXISTS transport_budget")

        connection.execute(
            """
            CREATE TABLE transport_budget (
                budget_id TEXT PRIMARY KEY,
                program_name TEXT NOT NULL,
                district TEXT,
                fiscal_year INTEGER,
                category TEXT,
                subcategory TEXT,
                allocated_amount NUMERIC,
                executed_amount NUMERIC,
                currency_code TEXT
            )
            """
        )

        connection.executemany(
            """
            INSERT INTO transport_budget
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            records,
        )

        connection.commit()

    finally:
        connection.close()

    print(f"SQLite source created: {path.name}")


def main() -> None:
    """Generate reproducible interoperability sample data."""

    SAMPLES.mkdir(parents=True, exist_ok=True)

    generate_excel()
    generate_sqlite()

    print("Sample data generation completed successfully.")


if __name__ == "__main__":
    main()
