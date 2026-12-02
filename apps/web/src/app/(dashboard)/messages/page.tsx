"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { allPages, jobsApi, meetingsApi } from "@/lib/api";
import { clientLabel } from "@/lib/utils";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { MessageForm, type MessageFormData } from "@/components/messages/MessageForm";

interface Message {
  id: number;
  job_id: number;
  meeting_date: string;
  meeting_time: string;
  title: string;
  notes?: string;
}

export default function MessagesPage() {
  const [jobId, setJobId] = React.useState("");
  const [isCreateOpen, setIsCreateOpen] = React.useState(false);
  React.useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setJobId(params.get("job") || "");
    if (params.get("new") === "1") setIsCreateOpen(true);
  }, []);
  const queryClient = useQueryClient();
  const createMutation = useMutation({
    mutationFn: ({ job_id, ...data }: MessageFormData) => meetingsApi.create(job_id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["messages"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setIsCreateOpen(false);
    },
  });
  const jobs = useQuery({
    queryKey: ["jobs", "all"],
    queryFn: () => allPages<{ id: number; client: string; city?: string; title: string }>(jobsApi.list),
  });
  const messages = useQuery({
    queryKey: ["messages", jobId],
    queryFn: () => allPages<Message>((params) => meetingsApi.list({ ...params, job_id: jobId ? Number(jobId) : undefined })),
  });
  const ordered = [...(messages.data || [])].sort((a, b) =>
    (b.meeting_date + b.meeting_time).localeCompare(a.meeting_date + a.meeting_time) || b.id - a.id
  );
  return <div className="space-y-6">
    <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Messages</h1>
        <p className="mt-1 text-muted-foreground">Logged conversations, emails, calls, and meeting notes. This is not a connected email inbox.</p>
      </div>
      <Dialog open={isCreateOpen} onOpenChange={(open) => { createMutation.reset(); setIsCreateOpen(open); }}>
        <DialogTrigger asChild>
          <Button><Plus className="mr-2 h-4 w-4" />Log message</Button>
        </DialogTrigger>
        <DialogContent className="max-w-lg">
          <DialogHeader><DialogTitle>Log a message</DialogTitle></DialogHeader>
          <MessageForm
            key={jobId}
            jobs={jobs.data || []}
            defaultJobId={jobId ? Number(jobId) : undefined}
            onSubmit={createMutation.mutate}
            isLoading={createMutation.isPending}
            errorMessage={createMutation.error?.message}
            onClose={() => setIsCreateOpen(false)}
          />
        </DialogContent>
      </Dialog>
    </div>
    <div className="space-y-2">
      <label htmlFor="message-job" className="text-sm font-medium">Job</label>
      <select id="message-job" value={jobId} onChange={(event) => setJobId(event.target.value)}
        className="block h-10 w-full max-w-xl rounded-md border border-input bg-background px-3">
        <option value="">All jobs</option>
        {jobs.data?.map((job) => <option key={job.id} value={job.id}>#{job.id} — {clientLabel(job.client, job.city)} — {job.title}</option>)}
      </select>
      {jobs.error && <p role="alert">Could not load jobs. <Button variant="link" onClick={() => jobs.refetch()}>Retry</Button></p>}
    </div>
    {messages.isLoading ? <p>Loading messages…</p> : messages.error ?
      <div role="alert">Could not load messages: {messages.error.message} <Button variant="link" onClick={() => messages.refetch()}>Retry</Button></div> :
      ordered.length === 0 ? <p className="text-muted-foreground">No messages logged{jobId ? " for this job" : ""}. Use <strong>Log message</strong> to record a call, email, or meeting.</p> :
      <div className="space-y-4">{ordered.map((message) => {
        const job = jobs.data?.find((item) => item.id === message.job_id);
        return <Card key={message.id}>
          <CardHeader>
            <CardTitle className="text-lg">{message.title}</CardTitle>
            <p className="text-sm text-muted-foreground">Job #{message.job_id}{job ? ` — ${clientLabel(job.client, job.city)} — ${job.title}` : ""}</p>
            <p className="text-sm text-muted-foreground">{message.meeting_date} at {message.meeting_time.slice(0, 5)}</p>
          </CardHeader>
          <CardContent><p className="whitespace-pre-wrap break-words">{message.notes || "No notes recorded."}</p></CardContent>
        </Card>;
      })}</div>}
  </div>;
}
