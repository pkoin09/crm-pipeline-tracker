"use client";

import * as React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { DialogFooter } from "@/components/ui/dialog";
import { clientLabel } from "@/lib/utils";

const messageSchema = z.object({
  job_id: z.coerce.number().int().min(1, "Pick the job this message belongs to"),
  title: z.string().trim().min(1, "Title is required"),
  meeting_date: z.string().min(1, "Date is required"),
  meeting_time: z.string().min(1, "Time is required"),
  notes: z.string().optional(),
});

export type MessageFormData = z.infer<typeof messageSchema>;

export interface MessageJob {
  id: number;
  client: string;
  city?: string;
  title: string;
}

interface MessageFormProps {
  jobs: MessageJob[];
  defaultJobId?: number;
  onSubmit: (data: MessageFormData) => void;
  isLoading?: boolean;
  errorMessage?: string;
  onClose: () => void;
}

const pad = (n: number) => String(n).padStart(2, "0");

/** Today's date and the current time in local time, as the native inputs expect. */
function nowParts() {
  const d = new Date();
  return {
    date: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`,
    time: `${pad(d.getHours())}:${pad(d.getMinutes())}`,
  };
}

export function MessageForm({ jobs, defaultJobId, onSubmit, isLoading, errorMessage, onClose }: MessageFormProps) {
  const now = React.useMemo(nowParts, []);
  const form = useForm<MessageFormData>({
    resolver: zodResolver(messageSchema),
    defaultValues: { job_id: defaultJobId || 0, title: "", meeting_date: now.date, meeting_time: now.time, notes: "" },
  });
  const errors = form.formState.errors;

  return (
    <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="message-form-job">Job *</Label>
        <select id="message-form-job" className="w-full h-10 rounded-md border border-input bg-background px-3 text-sm" {...form.register("job_id")}>
          <option value="0">Select a job</option>
          {jobs.map((job) => <option key={job.id} value={job.id}>{clientLabel(job.client, job.city)} — {job.title} (#{job.id})</option>)}
        </select>
        {jobs.length === 0 && <p className="text-sm">Create a job on the <a className="underline" href="/jobs?new=1">Jobs page</a> first.</p>}
        {errors.job_id && <p className="text-sm text-destructive">{errors.job_id.message}</p>}
      </div>

      <div className="space-y-2">
        <Label htmlFor="message-form-title">Title *</Label>
        <Input id="message-form-title" placeholder="Kickoff call, follow-up email…" {...form.register("title")} />
        {errors.title && <p className="text-sm text-destructive">{errors.title.message}</p>}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-2">
          <Label htmlFor="message-form-date">Date *</Label>
          <Input id="message-form-date" type="date" {...form.register("meeting_date")} />
          {errors.meeting_date && <p className="text-sm text-destructive">{errors.meeting_date.message}</p>}
        </div>
        <div className="space-y-2">
          <Label htmlFor="message-form-time">Time *</Label>
          <Input id="message-form-time" type="time" {...form.register("meeting_time")} />
          {errors.meeting_time && <p className="text-sm text-destructive">{errors.meeting_time.message}</p>}
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="message-form-notes">Notes</Label>
        <textarea id="message-form-notes" rows={4} placeholder="What was said, what's next"
          className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm" {...form.register("notes")} />
      </div>

      {errorMessage && <p role="alert" className="text-sm text-destructive">{errorMessage}</p>}
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose} disabled={isLoading}>Cancel</Button>
        <Button type="submit" disabled={isLoading}>{isLoading ? "Saving..." : "Log message"}</Button>
      </DialogFooter>
    </form>
  );
}
