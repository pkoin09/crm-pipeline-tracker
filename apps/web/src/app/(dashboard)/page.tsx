"use client";

import * as React from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Plus, TrendingUp, TrendingDown, AlertTriangle, DollarSign, Briefcase, FileText, CheckCircle, Clock, Calendar, Users } from "lucide-react";
import { clientLabel, formatCurrency, formatDate, cn } from "@/lib/utils";
import { useQuery } from "@tanstack/react-query";
import { dashboardApi } from "@/lib/api";

function StatCard({ title, value, icon: Icon, trend, trendUp = true, className }: {
  title: string;
  value: string | number;
  icon: React.ComponentType<{ className?: string }>;
  trend?: string;
  trendUp?: boolean;
  className?: string;
}) {
  return (
    <Card className={className}>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        <Icon className="h-4 w-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value}</div>
        {trend && (
          <div className={cn("text-xs flex items-center gap-1 mt-1", trendUp ? "text-green-600" : "text-red-600")}>
            {trendUp ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
            <span>{trend}</span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function QuickAction({ label, href, icon: Icon }: { label: string; href: string; icon: React.ComponentType<{ className?: string }> }) {
  return (
    <a
      href={href}
      className="flex flex-col items-center justify-center p-4 rounded-lg border bg-background hover:bg-accent transition-colors text-center"
    >
      <Icon className="h-6 w-6 text-muted-foreground mb-2" />
      <span className="text-sm font-medium">{label}</span>
    </a>
  );
}

export default function DashboardPage() {
  const { data: dashboard, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: dashboardApi.get,
  });

  if (isLoading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {[...Array(4)].map((_, i) => (
          <Card key={i}><CardContent className="h-24 animate-pulse bg-muted" /></Card>
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-12">
        <AlertTriangle className="h-12 w-12 text-destructive mx-auto mb-4" />
        <h2 className="text-xl font-semibold mb-2">Failed to load dashboard</h2>
        <p className="text-muted-foreground mb-4">{(error as Error).message}</p>
        <Button onClick={() => window.location.reload()}>Retry</Button>
      </div>
    );
  }

  const stats = dashboard?.stats;
  const pipeline = dashboard?.pipeline;
  const overdue = dashboard?.overdue || [];
  const followups = dashboard?.followups || [];
  const activity = dashboard?.activity || [];

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-muted-foreground mt-1">Overview of your pipeline and key metrics</p>
        </div>
        <div className="flex gap-2">
          <Button asChild>
            <a href="/jobs?new=1"><Plus className="h-4 w-4 mr-2" />New Job</a>
          </Button>
          <Button variant="outline" asChild>
            <a href="/invoices"><FileText className="h-4 w-4 mr-2" />New Invoice</a>
          </Button>
        </div>
      </div>

      {/* Stat Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4 2xl:grid-cols-7">
        <StatCard
          title="Active Jobs"
          value={stats?.active_jobs || 0}
          icon={Briefcase}
          trend={stats?.active_jobs ? "+2 this week" : undefined}
        />
        <StatCard
          title="Proposed"
          value={stats?.proposed_jobs || 0}
          icon={FileText}
          trend={stats?.proposed_jobs ? "+1 this week" : undefined}
        />
        <StatCard
          title="Completed"
          value={stats?.completed_jobs || 0}
          icon={CheckCircle}
        />
        <StatCard
          title="Paid"
          value={stats?.paid_jobs || 0}
          icon={DollarSign}
          trend={stats?.paid_jobs ? "+3 this month" : undefined}
          trendUp={true}
        />
        <StatCard
          title="Overdue Invoices"
          value={stats?.overdue_invoices || 0}
          icon={AlertTriangle}
          trend={overdue.length > 0 ? `${overdue.length} need attention` : undefined}
          trendUp={false}
          className={overdue.length > 0 ? "border-l-4 border-destructive" : ""}
        />
        <StatCard
          title="Revenue MTD"
          value={formatCurrency(stats?.revenue_mtd || 0)}
          icon={TrendingUp}
        />
        <StatCard
          title="Revenue YTD"
          value={formatCurrency(stats?.revenue_ytd || 0)}
          icon={DollarSign}
        />
      </div>

      {/* Pipeline Mini Kanban + Quick Actions */}
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center justify-between">
              Pipeline
              <span className="text-sm font-normal text-muted-foreground">
                {pipeline ? Object.values(pipeline as Record<string, number>).reduce((a, b) => a + b, 0) : 0} jobs
              </span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {pipeline ? (
              <div className="flex gap-2 overflow-x-auto pb-4">
                {[
                  { key: "APPLIED", label: "Applied", color: "bg-blue-500" },
                  { key: "PROPOSED", label: "Proposed", color: "bg-purple-500" },
                  { key: "ACCEPTED", label: "Accepted", color: "bg-indigo-500" },
                  { key: "COMPLETED", label: "Completed", color: "bg-teal-500" },
                  { key: "INVOICED", label: "Invoiced", color: "bg-orange-500" },
                  { key: "PAID", label: "Paid", color: "bg-emerald-500" },
                ].map((col) => (
                  <div key={col.key} className="flex-shrink-0 w-48">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-medium text-muted-foreground">{col.label}</span>
                      <span className="text-xs font-bold px-2 py-0.5 rounded bg-muted">
                        {pipeline[col.key as keyof typeof pipeline] || 0}
                      </span>
                    </div>
                    <div className="h-32 bg-muted/50 rounded border border-dashed flex items-center justify-center text-muted-foreground text-xs">
                      {pipeline[col.key as keyof typeof pipeline] > 0 ? (
                        <span>{pipeline[col.key as keyof typeof pipeline]} jobs</span>
                      ) : (
                        "Empty"
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="h-32 flex items-center justify-center text-muted-foreground">Loading...</div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Quick Actions</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <QuickAction label="New Job" href="/jobs?new=1" icon={Briefcase} />
            <QuickAction label="New Invoice" href="/invoices?new=1" icon={FileText} />
            <QuickAction label="Log Message" href="/messages?new=1" icon={Calendar} />
            <QuickAction label="New Client" href="/clients?new=1" icon={Users} />
          </CardContent>
        </Card>
      </div>

      {/* Overdue + Follow-ups */}
      <div className="grid gap-4 md:grid-cols-2">
        {overdue.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <AlertTriangle className="h-5 w-5 text-destructive" />
                Overdue Invoices ({overdue.length})
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3 max-h-64 overflow-y-auto">
                {overdue.slice(0, 5).map((inv: { job_id: number; seq: number; client: string; client_city?: string | null; title: string; balance: string; days_overdue: number }) => (
                  <div key={`${inv.job_id}-${inv.seq}`} className="p-3 rounded-lg border bg-destructive/5">
                    <div className="flex justify-between items-start">
                      <div>
                        <p className="font-medium">{clientLabel(inv.client, inv.client_city)}</p>
                        <p className="text-sm text-muted-foreground">{inv.title}</p>
                      </div>
                      <div className="text-right">
                        <p className="font-bold text-destructive">{formatCurrency(inv.balance)}</p>
                        <p className="text-xs text-muted-foreground">{inv.days_overdue} days overdue</p>
                      </div>
                    </div>
                  </div>
                ))}
                {overdue.length > 5 && (
                  <Button variant="link" className="w-full" asChild>
                    <a href="/invoices?status=OVERDUE">View all {overdue.length} overdue →</a>
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        )}

        {followups.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Clock className="h-5 w-5 text-orange-500" />
                Upcoming Follow-ups ({followups.length})
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3 max-h-64 overflow-y-auto">
                {followups.slice(0, 5).map((job: { job_id: number; client: string; client_city?: string | null; title: string; status: string; follow_up_date: string; days_until_due: number }) => (
                  <div key={job.job_id} className="p-3 rounded-lg border bg-orange/5">
                    <div className="flex justify-between items-start">
                      <div>
                        <p className="font-medium">{clientLabel(job.client, job.client_city)}</p>
                        <p className="text-sm text-muted-foreground">{job.title}</p>
                        <StatusBadge status={job.status} />
                      </div>
                      <div className="text-right">
                        <p className="font-medium">{formatDate(job.follow_up_date)}</p>
                        <p className="text-xs text-muted-foreground">
                          {job.days_until_due === 0 ? "Due today" : `${job.days_until_due} days`}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
                {followups.length > 5 && (
                  <Button variant="link" className="w-full" asChild>
                    <a href="/jobs?followup=true">View all {followups.length} →</a>
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        )}

        {overdue.length === 0 && followups.length === 0 && (
          <Card className="md:col-span-2">
            <CardContent className="py-12 text-center">
              <CheckCircle className="h-12 w-12 text-green-500 mx-auto mb-4" />
              <h3 className="text-lg font-medium mb-1">All caught up!</h3>
              <p className="text-muted-foreground">No overdue invoices or upcoming follow-ups.</p>
            </CardContent>
          </Card>
        )}
      </div>

      {/* Recent Activity */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Activity</CardTitle>
        </CardHeader>
        <CardContent>
          {activity.length > 0 ? (
            <div className="space-y-3">
              {activity.slice(0, 10).map((event: { id: number; job_title: string; client: string; client_city?: string | null; kind: string; occurred_at: string }) => (
                <div key={event.id} className="flex items-center gap-4 p-3 rounded-lg hover:bg-muted/50 transition-colors">
                  <div className="flex-shrink-0 w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center">
                    <span className="text-xs font-medium text-primary">{event.kind.charAt(0)}</span>
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium truncate">{event.job_title}</p>
                    <p className="text-xs text-muted-foreground">{clientLabel(event.client, event.client_city)} • {event.kind}</p>
                  </div>
                  <time className="text-xs text-muted-foreground whitespace-nowrap">
                    {formatDate(event.occurred_at)}
                  </time>
                </div>
              ))}
              <Button variant="link" asChild>
                <a href="/activity">View all activity →</a>
              </Button>
            </div>
          ) : (
            <div className="py-8 text-center text-muted-foreground">No recent activity</div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}