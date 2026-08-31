"use client";

import * as React from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { cn, formatCurrency } from "@/lib/utils";
import { useQuery } from "@tanstack/react-query";
import { dashboardApi } from "@/lib/api";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  AreaChart,
  Area,
  PieChart,
  Pie,
  Cell,
} from "recharts";

const COLORS = [
  "oklch(var(--primary))",
  "oklch(var(--brand-ink))",
  "oklch(var(--muted-foreground))",
  "hsl(142, 76%, 36%)",
  "hsl(262, 83%, 58%)",
  "hsl(38, 92%, 50%)",
];

export default function AnalyticsPage() {
  const [months, setMonths] = React.useState(12);

  const { data: dashboard, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: dashboardApi.get,
  });

  const { data: revenueData } = useQuery({
    queryKey: ["revenue", months],
    queryFn: () => dashboardApi.revenue(months),
  });

  const stats = dashboard?.stats;
  const pipeline = dashboard?.pipeline;
  const overdue = dashboard?.overdue || [];

  if (isLoading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {[...Array(4)].map((_, i) => (
          <Card key={i}><CardContent className="h-24 animate-pulse bg-muted" /></Card>
        ))}
      </div>
    );
  }

  const pipelineData = pipeline ? [
    { status: "Applied", count: pipeline.APPLIED, color: COLORS[0] },
    { status: "Proposed", count: pipeline.PROPOSED, color: COLORS[1] },
    { status: "Accepted", count: pipeline.ACCEPTED, color: COLORS[2] },
    { status: "Active", count: pipeline.ACTIVE, color: COLORS[3] },
    { status: "Completed", count: pipeline.COMPLETED, color: COLORS[4] },
    { status: "Invoiced", count: pipeline.INVOICED, color: COLORS[5] },
    { status: "Paid", count: pipeline.PAID, color: "hsl(142, 76%, 36%)" },
  ].filter((d) => d.count > 0) : [];

  const agingData = [
    { bucket: "1-30 days", count: overdue.filter((o: { aging_bucket: string }) => o.aging_bucket === "1-30").length, color: "hsl(38, 92%, 50%)" },
    { bucket: "31-60 days", count: overdue.filter((o: { aging_bucket: string }) => o.aging_bucket === "31-60").length, color: "hsl(25, 95%, 53%)" },
    { bucket: "61-90 days", count: overdue.filter((o: { aging_bucket: string }) => o.aging_bucket === "61-90").length, color: "hsl(15, 95%, 50%)" },
    { bucket: "90+ days", count: overdue.filter((o: { aging_bucket: string }) => o.aging_bucket === "90+").length, color: "hsl(0, 84%, 60%)" },
  ].filter((d) => d.count > 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Analytics</h1>
          <p className="text-muted-foreground mt-1">Revenue trends, pipeline health, and aging analysis</p>
        </div>
        <Select value={String(months)} onValueChange={(v) => setMonths(parseInt(v))}>
          <SelectTrigger className="w-[180px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="6">Last 6 months</SelectItem>
            <SelectItem value="12">Last 12 months</SelectItem>
            <SelectItem value="24">Last 24 months</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* Key Metrics */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Revenue MTD</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold">{formatCurrency(stats?.revenue_mtd || 0)}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Revenue YTD</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold">{formatCurrency(stats?.revenue_ytd || 0)}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Active Pipeline</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold">
              {pipeline ? pipeline.APPLIED + pipeline.PROPOSED + pipeline.ACCEPTED + pipeline.ACTIVE + pipeline.COMPLETED + pipeline.INVOICED : 0}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Overdue Amount</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-destructive">
              {formatCurrency(overdue.reduce((sum: number, o: { balance: string }) => sum + parseFloat(o.balance), 0))}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts Row 1: Revenue Trend + Pipeline Funnel */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Revenue Trend ({months} months)</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[300px]">
              {revenueData && revenueData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={revenueData}>
                    <defs>
                      <linearGradient id="colorRevenue" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="oklch(var(--primary))" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="oklch(var(--primary))" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
                    <XAxis dataKey="month" className="text-xs" tick={{ fill: "oklch(var(--muted-foreground))" }} />
                    <YAxis
                      className="text-xs"
                      tick={{ fill: "oklch(var(--muted-foreground))" }}
                      tickFormatter={(value) => formatCurrency(value)}
                    />
                    <Tooltip
                      formatter={(value: number) => [formatCurrency(value), "Revenue"]}
                      contentStyle={{
                        backgroundColor: "oklch(var(--card))",
                        border: "1px solid oklch(var(--border))",
                        borderRadius: "8px",
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="revenue"
                      stroke="oklch(var(--primary))"
                      fillOpacity={1}
                      fill="url(#colorRevenue)"
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-muted-foreground">No revenue data</div>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Pipeline Distribution</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[300px]">
              {pipelineData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pipelineData}
                      cx="50%"
                      cy="50%"
                      innerRadius={60}
                      outerRadius={100}
                      paddingAngle={2}
                      dataKey="count"
                      nameKey="status"
                      labelLine={false}
                    >
                      {pipelineData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(value: number) => [value, "Jobs"]}
                      contentStyle={{
                        backgroundColor: "oklch(var(--card))",
                        border: "1px solid oklch(var(--border))",
                        borderRadius: "8px",
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-muted-foreground">No pipeline data</div>
              )}
            </div>
            <ul className="mt-4 flex flex-wrap justify-center gap-x-4 gap-y-2 text-sm">
              {pipelineData.filter((entry) => entry.count > 0).map((entry) => (
                <li key={entry.status} className="flex items-center gap-2">
                  <span className="h-3 w-3 shrink-0 rounded-full" style={{ backgroundColor: entry.color }} />
                  <span>{entry.status}: {entry.count}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      {/* Charts Row 2: Monthly Revenue Bars + Aging */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Monthly Revenue & Invoice Count</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[300px]">
              {revenueData && revenueData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={revenueData}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
                    <XAxis dataKey="month" className="text-xs" tick={{ fill: "oklch(var(--muted-foreground))" }} />
                    <YAxis
                      className="text-xs"
                      tick={{ fill: "oklch(var(--muted-foreground))" }}
                      tickFormatter={(value) => formatCurrency(value)}
                    />
                    <Tooltip
                      formatter={(value: number, name: string) => [
                        name === "revenue" ? formatCurrency(value) : value,
                        name === "revenue" ? "Revenue" : "Invoices",
                      ]}
                      contentStyle={{
                        backgroundColor: "oklch(var(--card))",
                        border: "1px solid oklch(var(--border))",
                        borderRadius: "8px",
                      }}
                    />
                    <Bar dataKey="revenue" fill="oklch(var(--primary))" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-muted-foreground">No revenue data</div>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Overdue Aging Buckets</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[300px]">
              {agingData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={agingData} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
                    <XAxis type="number" className="text-xs" tick={{ fill: "oklch(var(--muted-foreground))" }} />
                    <YAxis dataKey="bucket" type="category" className="text-xs" tick={{ fill: "oklch(var(--muted-foreground))" }} width={100} />
                    <Tooltip
                      formatter={(value: number) => [value, "Invoices"]}
                      contentStyle={{
                        backgroundColor: "oklch(var(--card))",
                        border: "1px solid oklch(var(--border))",
                        borderRadius: "8px",
                      }}
                    />
                    <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                      {agingData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-muted-foreground">
                  <div className="text-center">
                    <p className="font-medium">No overdue invoices 🎉</p>
                    <p className="text-sm">All caught up!</p>
                  </div>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts Row 3: Pipeline Flow + Status Timeline */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Pipeline Funnel (Jobs per Stage)</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[300px]">
              {pipelineData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={pipelineData} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
                    <XAxis type="number" className="text-xs" tick={{ fill: "oklch(var(--muted-foreground))" }} />
                    <YAxis dataKey="status" type="category" className="text-xs" tick={{ fill: "oklch(var(--muted-foreground))" }} width={100} />
                    <Tooltip
                      formatter={(value: number) => [value, "Jobs"]}
                      contentStyle={{
                        backgroundColor: "oklch(var(--card))",
                        border: "1px solid oklch(var(--border))",
                        borderRadius: "8px",
                      }}
                    />
                    <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                      {pipelineData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-muted-foreground">No pipeline data</div>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Invoice Status Overview</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-[300px]">
              {revenueData && revenueData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={revenueData}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
                    <XAxis dataKey="month" className="text-xs" tick={{ fill: "oklch(var(--muted-foreground))" }} />
                    <YAxis
                      className="text-xs"
                      tick={{ fill: "oklch(var(--muted-foreground))" }}
                      tickFormatter={(value) => formatCurrency(value)}
                    />
                    <YAxis
                      yAxisId="right"
                      orientation="right"
                      className="text-xs"
                      tick={{ fill: "oklch(var(--muted-foreground))" }}
                      tickFormatter={(value) => value}
                    />
                    <Tooltip
                      formatter={(value: number, name: string) => [
                        name === "revenue" ? formatCurrency(value) : value,
                        name === "revenue" ? "Revenue" : "Invoices",
                      ]}
                      contentStyle={{
                        backgroundColor: "oklch(var(--card))",
                        border: "1px solid oklch(var(--border))",
                        borderRadius: "8px",
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="revenue"
                      stroke="oklch(var(--primary))"
                      strokeWidth={2}
                      dot={{ fill: "oklch(var(--primary))", strokeWidth: 2 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="invoice_count"
                      stroke="oklch(var(--brand-ink))"
                      strokeWidth={2}
                      strokeDasharray="5 5"
                      dot={{ fill: "oklch(var(--brand-ink))", strokeWidth: 2 }}
                      yAxisId="right"
                    />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-muted-foreground">No invoice data</div>
              )}
            </div>
            <div className="flex items-center gap-4 mt-4 text-sm text-muted-foreground">
              <div className="flex items-center gap-1">
                <div className="w-4 h-4 rounded bg-primary" />
                <span>Revenue</span>
              </div>
              <div className="flex items-center gap-1">
                <div className="w-4 h-1 border-t-2 border-dashed border-brand-ink" />
                <span>Invoice Count</span>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}