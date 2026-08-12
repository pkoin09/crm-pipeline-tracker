import typer
import duckdb
import os
from datetime import datetime, timedelta
from rich.console import Console
from rich.table import Table

app = typer.Typer(help="Minimal Freelance CRM & Pipeline CLI")
console = Console()
DB_FILE = "crm.db"

def get_db():
    conn = duckdb.connect(DB_FILE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY,
            client VARCHAR,
            title VARCHAR,
            url VARCHAR,
            pay VARCHAR,
            status VARCHAR DEFAULT 'APPLIED',
            applied_date DATE DEFAULT CURRENT_DATE,
            follow_up_date DATE,
            folder_path VARCHAR
        );
        CREATE SEQUENCE IF NOT EXISTS seq_job_id START 1;
    """)
    return conn

@app.command()
def add(client: str, title: str, url: str = "", pay: str = ""):
    """Log a new job application and create its local folder."""
    conn = get_db()
    
    # Get next sequential ID
    job_id = conn.execute("SELECT nextval('seq_job_id')").fetchone()[0]
    folder_name = f"{job_id:03d}_{client.lower().replace(' ', '_')}"
    folder_path = os.path.join("jobs", folder_name)
    os.makedirs(folder_path, exist_ok=True)
    
    follow_up = datetime.now().date() + timedelta(days=7)
    
    conn.execute("""
        INSERT INTO jobs (id, client, title, url, pay, follow_up_date, folder_path)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (job_id, client, title, url, pay, follow_up, folder_path))
    
    console.print(f"[bold green]✓ Logged Job #{job_id}:[/bold green] {title} for {client}")
    console.print(f"[dim]Folder: {folder_path}[/dim]")

@app.command()
def ls(status: str = typer.Argument("APPLIED", help="Status to filter by (APPLIED, ACTIVE, PAID, etc).")):
    """List jobs filtered by status (APPLIED, ACTIVE, PAID, etc)."""
    conn = get_db()
    results = conn.execute(
        "SELECT id, client, title, pay, follow_up_date FROM jobs WHERE status = ?", 
        [status.upper()]
    ).fetchall()
    
    table = Table(title=f"Jobs with status: {status.upper()}")
    table.add_column("ID", style="cyan")
    table.add_column("Client", style="bold")
    table.add_column("Title")
    table.add_column("Pay")
    table.add_column("Follow-up Date")
    
    for row in results:
        table.add_row(str(row[0]), row[1], row[2], row[3], str(row[4]))
        
    console.print(table)

@app.command()
def status(job_id: int, new_status: str):
    """Update job status (e.g. ACTIVE, DENIED, PAID)."""
    conn = get_db()
    conn.execute("UPDATE jobs SET status = ? WHERE id = ?", [new_status.upper(), job_id])
    console.print(f"[bold yellow]Updated Job #{job_id} to {new_status.upper()}[/bold yellow]")

if __name__ == "__main__":
    app()

