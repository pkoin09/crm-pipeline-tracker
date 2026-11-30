"""Dashboard service for analytics and overview."""

from typing import List, Dict, Any
from datetime import date, timedelta
from collections import defaultdict
from decimal import Decimal

from crm_core.db import get_db
from crm_core.models import InvoiceStatus
from crm_core.services.jobs import JobService
from crm_core.services.invoices import InvoiceService, _derived_status, _line_coverage
from crm_core.services.events import EventService


class DashboardService:
    def __init__(self, db=None):
        self.db = db if db is not None else get_db()
        self.job_service = JobService(db)
        self.invoice_service = InvoiceService(db)
        self.event_service = EventService(db)

    def get_dashboard(self) -> Dict[str, Any]:
        """Get full dashboard data."""
        stats = self.get_stats()
        pipeline = self.get_pipeline()
        revenue = self.get_revenue(12)
        overdue = self.get_overdue()
        followups = self.get_followups()
        activity = self.get_recent_activity()

        return {
            "stats": stats,
            "pipeline": pipeline,
            "revenue": revenue,
            "overdue": overdue,
            "followups": followups,
            "activity": activity,
        }

    def get_stats(self) -> Dict[str, Any]:
        """Get summary statistics."""
        # Active jobs (not DENIED, PAID)
        active_jobs = self.db.execute("""
            SELECT COUNT(*) FROM jobs
            WHERE status NOT IN ('DENIED', 'PAID')
        """).fetchone()[0]

        # Proposed jobs
        proposed_jobs = self.db.execute("""
            SELECT COUNT(*) FROM jobs WHERE status = 'PROPOSED'
        """).fetchone()[0]

        # Completed jobs
        completed_jobs = self.db.execute("""
            SELECT COUNT(*) FROM jobs WHERE status = 'COMPLETED'
        """).fetchone()[0]

        # Paid jobs
        paid_jobs = self.db.execute("""
            SELECT COUNT(*) FROM jobs WHERE status = 'PAID'
        """).fetchone()[0]

        # Overdue invoices - compute derived status
        conn = self.db or get_db()
        all_invoices = conn.execute("""
            SELECT i.job_id, i.seq FROM invoices i
        """).fetchall()
        overdue_count = 0
        for job_id, seq in all_invoices:
            if _derived_status(job_id, seq) == InvoiceStatus.OVERDUE.value:
                overdue_count += 1

        # Revenue MTD
        today = date.today()
        start_of_month = today.replace(day=1)
        revenue_mtd = self.db.execute("""
            SELECT COALESCE(SUM(amount), 0)
            FROM invoice_payments p
            JOIN invoices i ON p.job_id = i.job_id AND p.seq = i.seq
            WHERE p.paid_date >= ? AND p.paid_date <= ?
        """, [start_of_month.isoformat(), today.isoformat()]).fetchone()[0]

        # Revenue YTD
        start_of_year = today.replace(month=1, day=1)
        revenue_ytd = self.db.execute("""
            SELECT COALESCE(SUM(amount), 0)
            FROM invoice_payments p
            JOIN invoices i ON p.job_id = i.job_id AND p.seq = i.seq
            WHERE p.paid_date >= ? AND p.paid_date <= ?
        """, [start_of_year.isoformat(), today.isoformat()]).fetchone()[0]

        return {
            "active_jobs": active_jobs or 0,
            "proposed_jobs": proposed_jobs or 0,
            "completed_jobs": completed_jobs or 0,
            "paid_jobs": paid_jobs or 0,
            "overdue_invoices": overdue_count or 0,
            "revenue_mtd": f"{revenue_mtd or 0:.2f}",
            "revenue_ytd": f"{revenue_ytd or 0:.2f}",
        }

    def get_pipeline(self) -> Dict[str, int]:
        """Get pipeline counts by status."""
        rows = self.db.execute("""
            SELECT status, COUNT(*) as count
            FROM jobs
            WHERE status != 'DENIED'
            GROUP BY status
        """).fetchall()

        counts = {
            "APPLIED": 0, "PROPOSED": 0, "ACCEPTED": 0, "ACTIVE": 0,
            "COMPLETED": 0, "INVOICED": 0, "PAID": 0, "DENIED": 0,
        }
        for row in rows:
            counts[row[0]] = row[1]

        return counts

    def get_revenue(self, months: int = 12) -> List[Dict[str, Any]]:
        """Get revenue data for the last N months."""
        today = date.today()
        results = []

        for i in range(months - 1, -1, -1):
            month_index = today.year * 12 + today.month - 1 - i
            month_date = date(month_index // 12, month_index % 12 + 1, 1)
            month_start = month_date.replace(day=1)
            if month_date.month == 12:
                month_end = month_date.replace(year=month_date.year + 1, month=1, day=1) - timedelta(days=1)
            else:
                month_end = month_date.replace(month=month_date.month + 1, day=1) - timedelta(days=1)

            row = self.db.execute("""
                SELECT
                    COALESCE(SUM(p.amount), 0) as revenue,
                    COUNT(DISTINCT (p.job_id, p.seq)) as invoice_count
                FROM invoice_payments p
                JOIN invoices i ON p.job_id = i.job_id AND p.seq = i.seq
                WHERE p.paid_date >= ? AND p.paid_date <= ?
            """, [month_start.isoformat(), month_end.isoformat()]).fetchone()

            results.append({
                "month": month_date.strftime("%Y-%m"),
                "revenue": f"{row[0] or 0:.2f}",
                "invoice_count": row[1] or 0,
            })

        return results

    def get_overdue(self) -> List[Dict[str, Any]]:
        """Get overdue invoices with aging."""
        today = date.today()
        conn = self.db or get_db()
        rows = conn.execute("""
            SELECT
                i.job_id, i.seq, j.client, j.title,
                i.folder_path, u.city
            FROM invoices i
            JOIN jobs j ON i.job_id = j.id
            LEFT JOIN users u ON u.id = j.user_id
        """).fetchall()

        overdue = []
        for job_id, seq, client, title, folder_path, client_city in rows:
            st = _derived_status(job_id, seq)
            if st != InvoiceStatus.OVERDUE.value:
                continue

            # Get schedule to find earliest due date and total/balance
            schedule = conn.execute("""
                SELECT line, due_date, amount FROM invoice_schedule
                WHERE job_id = ? AND seq = ? ORDER BY line
            """, [job_id, seq]).fetchall()

            payments = conn.execute("""
                SELECT line, amount FROM invoice_payments
                WHERE job_id = ? AND seq = ? ORDER BY paid_date, id
            """, [job_id, seq]).fetchall()

            coverage = _line_coverage(conn, job_id, seq)

            total = sum(Decimal(s[2]) for s in schedule)
            paid = sum((Decimal(amount) for _line, amount in payments), Decimal("0"))
            balance = total - paid

            # Find earliest unpaid due date
            earliest_due = None
            for line, due_date, amount in schedule:
                if coverage.get(line, Decimal("0")) < Decimal(amount):
                    earliest_due = due_date
                    break

            if earliest_due:
                days = (today - earliest_due).days
                if days <= 30:
                    bucket = "1-30"
                elif days <= 60:
                    bucket = "31-60"
                elif days <= 90:
                    bucket = "61-90"
                else:
                    bucket = "90+"

                overdue.append({
                    "job_id": job_id,
                    "seq": seq,
                    "client": client,
                    "client_city": client_city,
                    "title": title,
                    "total": f"{float(total):.2f}",
                    "balance": f"{float(balance):.2f}",
                    "due_date": earliest_due.isoformat() if earliest_due else None,
                    "days_overdue": days,
                    "aging_bucket": bucket,
                })

        # Sort by days_overdue DESC
        overdue.sort(key=lambda x: x["days_overdue"], reverse=True)
        return overdue

    def get_followups(self) -> List[Dict[str, Any]]:
        """Get jobs with upcoming follow-up dates."""
        today = date.today()
        next_week = today + timedelta(days=7)

        rows = self.db.execute("""
            SELECT j.id, j.client, j.title, j.status, j.follow_up_date,
                   (CAST(j.follow_up_date AS DATE) - CAST(? AS DATE)) as days_until,
                   u.city
            FROM jobs j
            LEFT JOIN users u ON u.id = j.user_id
            WHERE j.follow_up_date IS NOT NULL
            AND j.follow_up_date <= ?
            AND j.status NOT IN ('DENIED', 'PAID')
            ORDER BY j.follow_up_date
        """, [today.isoformat(), next_week.isoformat()]).fetchall()

        followups = []
        for row in rows:
            followups.append({
                "job_id": row[0],
                "client": row[1],
                "title": row[2],
                "status": row[3],
                "follow_up_date": row[4],
                "days_until_due": max(0, int(row[5])),
                "client_city": row[6],
            })

        return followups

    def get_recent_activity(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get recent activity events."""
        rows = self.db.execute("""
            SELECT e.id, e.job_id, j.title as job_title, j.client,
                   e.kind, e.doc_path, e.occurred_at, e.notes, u.city
            FROM job_events e
            JOIN jobs j ON e.job_id = j.id
            LEFT JOIN users u ON u.id = j.user_id
            WHERE e.job_id > 0
            ORDER BY e.occurred_at DESC
            LIMIT ?
        """, [limit]).fetchall()

        activity = []
        for row in rows:
            activity.append({
                "id": row[0],
                "job_id": row[1],
                "job_title": row[2],
                "client": row[3],
                "kind": row[4],
                "doc_path": row[5],
                "occurred_at": row[6],
                "notes": row[7],
                "client_city": row[8],
            })

        return activity