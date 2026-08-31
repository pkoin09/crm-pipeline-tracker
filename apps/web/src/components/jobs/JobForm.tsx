"use client";

import * as React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { DialogFooter } from "@/components/ui/dialog";
import { useQuery } from "@tanstack/react-query";
import { allPages, usersApi } from "@/lib/api";

const jobSchema = z.object({
  user_id: z.coerce.number().int().min(1, "Select a client"),
  client: z.string(),
  title: z.string().trim().min(1, "Job title is required"),
  url: z.string().url("Invalid URL").optional().or(z.literal("")),
  pay: z.string().optional(),
});

export type JobFormData = z.infer<typeof jobSchema>;

interface JobFormProps {
  initialData?: Partial<JobFormData> & { id?: number };
  onSubmit: (data: JobFormData) => void;
  isLoading?: boolean;
  errorMessage?: string;
  onClose: () => void;
}

export function JobForm({ initialData, onSubmit, isLoading, errorMessage, onClose }: JobFormProps) {
  const clients = useQuery({ queryKey: ["clients", "all"], queryFn: () => allPages<{ id: number; name: string; email?: string }>(usersApi.list) });
  const form = useForm<JobFormData>({
    resolver: zodResolver(jobSchema),
    defaultValues: {
      user_id: initialData?.user_id || 0,
      client: initialData?.client || "",
      title: initialData?.title || "",
      url: initialData?.url || "",
      pay: initialData?.pay || "",
    },
  });

  const handleSubmit = (data: JobFormData) => {
    // Keep explicit blanks so clearing a field updates the stored value.
    const cleanData = {
      ...data,
      url: data.url || "",
      pay: data.pay || "",
    };
    onSubmit(cleanData);
  };

  return (
    <form onSubmit={form.handleSubmit(handleSubmit)} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="client">Client *</Label>
        {initialData?.id ? <>
          <input type="hidden" {...form.register("user_id")} />
          <p id="client" className="rounded-md border px-3 py-2">{initialData.client} (#{initialData.user_id})</p>
        </> : <select id="client" className="w-full h-10 rounded-md border border-input bg-background px-3 text-sm" {...form.register("user_id")} onChange={(event) => {
          const id = Number(event.target.value);
          form.setValue("user_id", id, { shouldValidate: true });
          form.setValue("client", clients.data?.find((client) => client.id === id)?.name || "");
        }}>
          <option value="0">Select a client</option>
          {clients.data?.map((client) => <option key={client.id} value={client.id}>{client.name} — {client.email || "No email"} (#{client.id})</option>)}
        </select>}
        {initialData?.id && <p className="text-sm text-muted-foreground">Create a new job to use a different client.</p>}
        {clients.isLoading && <p>Loading clients…</p>}
        {clients.error && <p role="alert">Could not load clients: {clients.error.message} <Button type="button" variant="link" onClick={() => clients.refetch()}>Retry</Button></p>}
        {clients.data?.length === 0 && <p>Create a client on the <a className="underline" href="/clients">Clients page</a> first.</p>}
        {form.formState.errors.user_id && <p className="text-sm text-destructive">{form.formState.errors.user_id.message}</p>}
      </div>

      <div className="space-y-2">
        <Label htmlFor="title">Job Title *</Label>
        <Input
          id="title"
          placeholder="Job title"
          {...form.register("title")}
        />
        {form.formState.errors.title && (
          <p className="text-sm text-destructive">{form.formState.errors.title.message}</p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="url">URL</Label>
        <Input
          id="url"
          type="url"
          placeholder="https://example.com/job"
          {...form.register("url")}
        />
        {form.formState.errors.url && (
          <p className="text-sm text-destructive">{form.formState.errors.url.message}</p>
        )}
      </div>

      <div className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="pay">Pay</Label>
          <Input
            id="pay"
            placeholder="$5,000"
            {...form.register("pay")}
          />
        </div>

      </div>

      <p className="text-sm text-muted-foreground">Location comes from the client profile. Edit it on the Clients page.</p>
      {errorMessage && <p role="alert" className="text-sm text-destructive">{errorMessage}</p>}
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose} disabled={isLoading}>
          Cancel
        </Button>
        <Button type="submit" disabled={isLoading}>
          {isLoading ? "Saving..." : initialData?.id ? "Update Job" : "Create Job"}
        </Button>
      </DialogFooter>
    </form>
  );
}