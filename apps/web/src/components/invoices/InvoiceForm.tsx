"use client";

import * as React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { DialogFooter } from "@/components/ui/dialog";

const invoiceSchema = z.object({
  job_id: z.coerce.number().min(1, "Please select a job"),
  amount: z.string().min(1, "Amount is required"),
  installments: z.coerce.number().min(1).max(12).default(1),
  every: z.enum(["month", "week", "days"]).default("month"),
  first_due: z.string().optional(),
  anchor_day: z.preprocess((value) => value === "" ? undefined : value, z.coerce.number().int().min(1).max(31).optional()),
  memo: z.string().optional(),
});

export type InvoiceFormData = z.infer<typeof invoiceSchema>;

interface InvoiceFormProps {
  jobs: Array<{ id: number; client: string; title: string }>;
  onSubmit: (data: InvoiceFormData) => void;
  isLoading?: boolean;
  errorMessage?: string;
  onClose: () => void;
}

export function InvoiceForm({ jobs, onSubmit, isLoading, errorMessage, onClose }: InvoiceFormProps) {
  const form = useForm<InvoiceFormData>({
    resolver: zodResolver(invoiceSchema),
    defaultValues: {
      job_id: 0,
      amount: "",
      installments: 1,
      every: "month",
      first_due: "",
      anchor_day: undefined,
      memo: "",
    },
  });

  const handleSubmit = (data: InvoiceFormData) => {
    const cleanData = {
      ...data,
      first_due: data.first_due || undefined,
      anchor_day: data.anchor_day || undefined,
      memo: data.memo || undefined,
    };
    onSubmit(cleanData);
  };

  const [showAdvanced, setShowAdvanced] = React.useState(false);

  return (
    <form onSubmit={form.handleSubmit(handleSubmit)} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="job_id">Job *</Label>
        <Select
          value={String(form.watch("job_id") || "")}
          onValueChange={(value) => form.setValue("job_id", parseInt(value))}
        >
          <SelectTrigger id="job_id">
            <SelectValue placeholder="Select a job" />
          </SelectTrigger>
          <SelectContent>
            {jobs.map((job) => (
              <SelectItem key={job.id} value={String(job.id)}>
                #{job.id} · {job.client} — {job.title}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {form.formState.errors.job_id && (
          <p className="text-sm text-destructive">{form.formState.errors.job_id.message}</p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="amount">Total Amount *</Label>
        <Input
          id="amount"
          placeholder="$5,000"
          {...form.register("amount")}
        />
        {form.formState.errors.amount && (
          <p className="text-sm text-destructive">{form.formState.errors.amount.message}</p>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="installments">Installments</Label>
          <Select value={String(form.watch("installments"))} onValueChange={(v) => form.setValue("installments", parseInt(v))}>
            <SelectTrigger id="installments">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {[1, 2, 3, 4, 6, 12].map((n) => (
                <SelectItem key={n} value={String(n)}>{n} {n === 1 ? "payment" : "payments"}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="space-y-2">
          <Label htmlFor="every">Frequency</Label>
          <Select value={form.watch("every")} onValueChange={(v) => form.setValue("every", v as any)}>
            <SelectTrigger id="every">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="month">Monthly</SelectItem>
              <SelectItem value="week">Weekly</SelectItem>
              <SelectItem value="days">Daily</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      <Button type="button" variant="outline" className="w-full" onClick={() => setShowAdvanced(!showAdvanced)}>
        {showAdvanced ? "Hide" : "Show"} Advanced Options
      </Button>

      {showAdvanced && (
        <div className="space-y-4 border-t pt-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="first_due">First Due Date</Label>
              <Input
                id="first_due"
                type="date"
                {...form.register("first_due")}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="anchor_day">Anchor Day (1-31)</Label>
              <Input
                id="anchor_day"
                type="number"
                min="1"
                max="31"
                {...form.register("anchor_day")}
              />
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="memo">Memo</Label>
            <Input
              id="memo"
              placeholder="Notes for the invoice..."
              {...form.register("memo")}
            />
          </div>
        </div>
      )}

      {jobs.length === 0 && !isLoading && <p>Create a job on the <a className="underline" href="/jobs">Jobs page</a> first.</p>}
      {errorMessage && <p role="alert" className="text-sm text-destructive">{errorMessage}</p>}
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose} disabled={isLoading}>
          Cancel
        </Button>
        <Button type="submit" disabled={isLoading || jobs.length === 0}>
          {isLoading ? "Creating..." : "Create Invoice"}
        </Button>
      </DialogFooter>
    </form>
  );
}