"use client";

import * as React from "react";
import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { StatusBadge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Plus, Search, Download, Eye, DollarSign, AlertTriangle, CheckCircle } from "lucide-react";
import { cn, clientLabel, formatCurrency, formatDate } from "@/lib/utils";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { invoicesApi, jobsApi, allPages, downloadDocument } from "@/lib/api";
import { Invoice, InvoiceStatus } from "@/types/invoices";
import { InvoiceForm } from "@/components/invoices/InvoiceForm";

const STATUS_OPTIONS: { value: InvoiceStatus | "all"; label: string }[] = [
  { value: "all", label: "All Statuses" },
  { value: "SENT", label: "Sent" },
  { value: "PAID", label: "Paid" },
  { value: "PARTIAL", label: "Partial" },
  { value: "OVERDUE", label: "Overdue" },
];

export default function InvoicesPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<InvoiceStatus | "all">("all");
  const [page, setPage] = useState(1);
  const [selectedInvoice, setSelectedInvoice] = useState<Invoice | null>(null);
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);


  const { data: invoicesData, isLoading, error, refetch } = useQuery({
    queryKey: ["invoices", search, statusFilter, page],
    queryFn: () =>
      invoicesApi.list({
        search: search || undefined,
        status: statusFilter !== "all" ? statusFilter : undefined,
        page,
        page_size: 20,
      }),
  });

  const jobsQuery = useQuery({ queryKey: ["jobs", "all"], queryFn: () => allPages<{ id: number; client: string; title: string }>(jobsApi.list) });
  const pdfMutation = useMutation({ mutationFn: ({ job_id, seq, invoice_number }: Invoice) => downloadDocument(invoicesApi.pdf(job_id, seq), `${invoice_number}.pdf`) });

  React.useEffect(() => {
    if (new URLSearchParams(window.location.search).get("new") === "1") setIsCreateDialogOpen(true);
  }, []);

  const createMutation = useMutation({
    mutationFn: ({ jobId, data }: { jobId: number; data: any }) => invoicesApi.create(jobId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["invoices"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setIsCreateDialogOpen(false);
    },
  });

  const payMutation = useMutation({
    mutationFn: ({ jobId, seq, data }: { jobId: number; seq: number; data: any }) =>
      invoicesApi.pay(jobId, seq, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["invoices"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setSelectedInvoice(null);
    },
  });

  const invoices = invoicesData?.items || [];
  const totalPages = invoicesData?.total_pages || 1;
  const total = invoicesData?.total || 0;

  const handlePay = (invoice: Invoice) => {
    payMutation.reset();
    setSelectedInvoice(invoice);
  };

  if (isLoading && page === 1) {
    return (
      <div className="space-y-4">
        <div className="animate-pulse">
          <div className="h-8 bg-muted rounded w-1/4 mb-4" />
          <div className="h-48 bg-muted rounded" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Invoices</h1>
          <p className="text-muted-foreground mt-1">Manage invoices and payments</p>
        </div>
        <Dialog open={isCreateDialogOpen} onOpenChange={(open) => { createMutation.reset(); setIsCreateDialogOpen(open); }}>
          <DialogTrigger asChild>
            <Button><Plus className="h-4 w-4 mr-2" />New Invoice</Button>
          </DialogTrigger>
          <DialogContent className="max-w-lg">
            <DialogHeader>
              <DialogTitle>Create New Invoice</DialogTitle>
            </DialogHeader>
            {jobsQuery.error && <Button variant="link" onClick={() => jobsQuery.refetch()}>Retry loading jobs</Button>}
            <InvoiceForm
              jobs={jobsQuery.data || []}
              onSubmit={(data) => createMutation.mutate({ jobId: data.job_id, data })}
              isLoading={createMutation.isPending || jobsQuery.isLoading}
              errorMessage={createMutation.error?.message || jobsQuery.error?.message}
              onClose={() => setIsCreateDialogOpen(false)}
            />
          </DialogContent>
        </Dialog>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex flex-col sm:flex-row gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                placeholder="Search invoices..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                className="pl-10"
              />
            </div>
            <Select value={statusFilter} onValueChange={(value) => { setStatusFilter(value as InvoiceStatus | "all"); setPage(1); }}>
              <SelectTrigger className="w-[200px]">
                <SelectValue placeholder="Filter by status" />
              </SelectTrigger>
              <SelectContent>
                {STATUS_OPTIONS.map((opt) => (
                  <SelectItem key={opt.value} value={opt.value}>
                    {opt.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>

      {pdfMutation.error && <p role="alert" className="text-destructive">{pdfMutation.error.message}</p>}
      {/* Invoices Table */}
      <Card>
        <CardContent>
          {error ? <p role="alert" className="py-6 text-destructive">Could not load invoices: {error.message} <Button variant="link" onClick={() => refetch()}>Retry</Button></p> : invoices.length === 0 ? (
            <div className="py-12 text-center">
              <p className="text-muted-foreground">No invoices found</p>
              <Button variant="link" className="mt-2" onClick={() => { createMutation.reset(); setIsCreateDialogOpen(true); }}>
                Create your first invoice
              </Button>
            </div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Invoice</TableHead>
                      <TableHead>Client</TableHead>
                      <TableHead>Job</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Total</TableHead>
                      <TableHead className="text-right">Balance</TableHead>
                      <TableHead className="hidden md:table-cell">Due Date</TableHead>
                      <TableHead className="w-48">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {invoices.map((invoice: Invoice) => (
                      <TableRow key={`${invoice.job_id}-${invoice.seq}`}>
                        <TableCell className="font-mono text-sm">{invoice.invoice_number}</TableCell>
                        <TableCell className="font-medium">{clientLabel(invoice.client, invoice.user?.city)}</TableCell>
                        <TableCell className="max-w-xs truncate">{invoice.title}</TableCell>
                        <TableCell>
                          <StatusBadge status={invoice.status} />
                        </TableCell>
                        <TableCell className="text-right font-mono">{formatCurrency(invoice.total)}</TableCell>
                        <TableCell className="text-right font-mono font-bold">
                          {formatCurrency(invoice.balance)}
                        </TableCell>
                        <TableCell className="hidden md:table-cell">
                          {nextDue(invoice) ? formatDate(nextDue(invoice)!.due_date) : "—"}
                        </TableCell>
                        <TableCell>
                          <div className="flex items-center gap-2">
                            <span title={pdfMutation.isPending ? "Preparing PDF…" : "Download PDF"} className="inline-flex">
                              <Button variant="ghost" size="icon" disabled={pdfMutation.isPending} onClick={() => pdfMutation.mutate(invoice)} aria-label="Download PDF">
                                <Download className="h-4 w-4" />
                              </Button>
                            </span>
                            <span title={invoice.status === "PAID" ? "Fully paid" : "Record payment"} className="inline-flex">
                              <Button variant="ghost" size="icon" onClick={() => handlePay(invoice)} aria-label="Record payment" disabled={invoice.status === "PAID"}>
                                <DollarSign className="h-4 w-4" />
                              </Button>
                            </span>
                            <Button variant="ghost" size="icon" onClick={() => window.open(invoicesApi.preview(invoice.job_id, invoice.seq), "_blank")} aria-label="Preview PDF" title="Preview PDF">
                              <Eye className="h-4 w-4" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>

              {/* Pagination */}
              {totalPages > 1 && (
                <div className="flex items-center justify-between mt-4">
                  <p className="text-sm text-muted-foreground">
                    Page {page} of {totalPages} ({total} total)
                  </p>
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm" disabled={page === 1} onClick={() => setPage(page - 1)}>
                      Previous
                    </Button>
                    <Button variant="outline" size="sm" disabled={page === totalPages} onClick={() => setPage(page + 1)}>
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>

      {/* Payment Dialog */}
      <Dialog open={!!selectedInvoice} onOpenChange={() => setSelectedInvoice(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Record Payment</DialogTitle>
          </DialogHeader>
          {selectedInvoice && (
            <PaymentForm
              invoice={selectedInvoice}
              onSubmit={(data) => payMutation.mutate({ jobId: selectedInvoice.job_id, seq: selectedInvoice.seq, data })}
              isLoading={payMutation.isPending}
              errorMessage={payMutation.error?.message}
              onClose={() => setSelectedInvoice(null)}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

/** What's still owed on one schedule line (payments against it, refunds negative). */
function lineRemaining(invoice: Invoice, l: Invoice["schedule"][number]): number {
  const paid = invoice.payments.filter((p) => p.line === l.line).reduce((sum, p) => sum + Number(p.amount), 0);
  return Number(l.amount) - paid;
}

/** The earliest installment not yet fully paid; undefined once the invoice is settled. */
function nextDue(invoice: Invoice) {
  return invoice.schedule.find((l) => lineRemaining(invoice, l) > 0);
}

function PaymentForm({ invoice, onSubmit, isLoading, errorMessage, onClose }: { invoice: Invoice; onSubmit: (data: any) => void; isLoading?: boolean; errorMessage?: string; onClose: () => void }) {
  const [amount, setAmount] = React.useState(() => Number(invoice.balance).toFixed(2));
  const [paidDate, setPaidDate] = React.useState(() => {
    // Local date, not UTC: toISOString() rolls to tomorrow in the evening west of UTC.
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  });
  const [notes, setNotes] = React.useState("");
  const [line, setLine] = React.useState("auto");

  const unpaidLines = invoice.schedule.filter((l) => lineRemaining(invoice, l) > 0);

  // Prefill the amount: the whole balance for auto-apply, else what's left on that installment.
  const selectLine = (value: string) => {
    setLine(value);
    const chosen = invoice.schedule.find((l) => String(l.line) === value);
    setAmount((chosen ? lineRemaining(invoice, chosen) : Number(invoice.balance)).toFixed(2));
  };

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <Label>Invoice</Label>
        <p className="text-sm text-muted-foreground">
          {invoice.invoice_number} - {clientLabel(invoice.client, invoice.user?.city)} - {invoice.title}
        </p>
        <p className="text-sm font-medium">
          Balance: <span className="text-destructive">{formatCurrency(invoice.balance)}</span>
        </p>
      </div>

      {unpaidLines.length > 0 && (
        <div className="space-y-2">
          <Label htmlFor="line">Installment (optional)</Label>
          <Select value={line} onValueChange={selectLine}>
            <SelectTrigger id="line">
              <SelectValue placeholder="Select installment" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="auto">All / Auto-apply</SelectItem>
              {unpaidLines.map((l) => (
                <SelectItem key={l.line} value={String(l.line)}>
                  Installment {l.line} - {formatCurrency(l.amount)} due {formatDate(l.due_date)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="amount">Amount</Label>
          <Input
            id="amount"
            placeholder="0.00"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="paid_date">Date</Label>
          <Input
            id="paid_date"
            type="date"
            value={paidDate}
            onChange={(e) => setPaidDate(e.target.value)}
          />
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="notes">Notes</Label>
        <Input
          id="notes"
          placeholder="Payment reference, check number, etc."
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
        />
      </div>

      {errorMessage && <p role="alert" className="text-sm text-destructive">{errorMessage}</p>}
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose} disabled={isLoading}>
          Cancel
        </Button>
        <Button onClick={() => onSubmit({ amount, paid_date: paidDate, notes, line: line !== "auto" ? parseInt(line) : undefined })} disabled={isLoading || !amount}>
          {isLoading ? "Recording..." : "Record Payment"}
        </Button>
      </DialogFooter>
    </div>
  );
}
