"use client";

import * as React from "react";
import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/badge";
import { Plus, Search, Filter, ChevronDown, GripVertical } from "lucide-react";
import { cn, formatCurrency, formatDateShort } from "@/lib/utils";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { jobsApi, allPages } from "@/lib/api";
import { JobStatus, ALLOWED_TRANSITIONS } from "@/types/jobs";
import {
  DragDropContext,
  Droppable,
  Draggable,
  DropResult,
} from "@hello-pangea/dnd";

const STATUS_ORDER: JobStatus[] = [
  "APPLIED",
  "PROPOSED",
  "ACCEPTED",
  "ACTIVE",
  "COMPLETED",
  "INVOICED",
  "PAID",
  "DENIED",
];

const STATUS_LABELS: Record<JobStatus, string> = {
  APPLIED: "Applied",
  PROPOSED: "Proposed",
  ACCEPTED: "Accepted",
  ACTIVE: "Active",
  COMPLETED: "Completed",
  INVOICED: "Invoiced",
  PAID: "Paid",
  DENIED: "Denied",
};

interface Job {
  id: number;
  client: string;
  title: string;
  status: JobStatus;
  pay: string;
  city?: string;
  follow_up_date?: string;
  folder_path: string;
}

function JobCard({ job, index }: { job: Job; index: number }) {
  return (
    <Draggable draggableId={String(job.id)} index={index}>
      {(provided, snapshot) => (
        <div
          ref={provided.innerRef}
          {...provided.draggableProps}
          {...provided.dragHandleProps}
          className={cn(
            "bg-card border rounded-lg p-3 shadow-sm transition-shadow",
            snapshot.isDragging && "shadow-lg ring-2 ring-primary"
          )}
        >
          <div className="flex items-start justify-between gap-2">
            <div className="flex-1 min-w-0">
              <h4 className="font-medium text-sm truncate">{job.title}</h4>
              <p className="text-xs text-muted-foreground truncate">{job.client}</p>
              {job.city && (
                <p className="text-xs text-muted-foreground">{job.city}</p>
              )}
              {job.follow_up_date && (
                <div className="flex items-center gap-1 mt-1 text-xs text-orange-600 dark:text-orange-400">
                  <span>📅</span>
                  <span>{formatDateShort(job.follow_up_date)}</span>
                </div>
              )}
            </div>
            <StatusBadge status={job.status} />
          </div>
          <div className="mt-2 flex items-center justify-between">
            <span className="text-sm font-medium text-muted-foreground">
              {formatCurrency(job.pay)}
            </span>
            <div className="flex items-center gap-1">
              <GripVertical className="h-4 w-4 text-muted-foreground cursor-grab" />
            </div>
          </div>
        </div>
      )}
    </Draggable>
  );
}

function Column({ status, jobs, title }: { status: JobStatus; jobs: Job[]; title: string }) {
  return (
    <Droppable droppableId={status}>
      {(provided, snapshot) => (
        <div
          ref={provided.innerRef}
          {...provided.droppableProps}
          className={cn(
            "flex flex-col min-w-[280px] max-w-[280px] bg-muted/30 rounded-lg",
            snapshot.isDraggingOver && "bg-primary/10 ring-2 ring-primary/50"
          )}
        >
          <div className="p-3 border-b flex items-center justify-between">
            <h3 className="font-semibold text-sm flex items-center gap-2">
              <StatusBadge status={status} />
              <span>{title}</span>
            </h3>
            <span className="text-xs text-muted-foreground bg-muted px-2 py-0.5 rounded">
              {jobs.length}
            </span>
          </div>
          <div
            className="flex-1 overflow-y-auto p-2 space-y-2"
            style={{ minHeight: "200px" }}
          >
            {jobs.map((job, index) => (
              <JobCard key={job.id} job={job} index={index} />
            ))}
            {provided.placeholder}
          </div>
        </div>
      )}
    </Droppable>
  );
}

export default function PipelinePage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [filterStatus, setFilterStatus] = useState<JobStatus | "all">("all");

  const { data: jobsData, isLoading, error } = useQuery({
    queryKey: ["jobs", "all"],
    queryFn: () => allPages<Job>(jobsApi.list).then((items) => ({ items })),
  });

  const allJobs = jobsData?.items || [];

  // Filter jobs
  const filteredJobs = allJobs.filter((job: Job) => {
    const matchesSearch =
      !search ||
      job.client.toLowerCase().includes(search.toLowerCase()) ||
      job.title.toLowerCase().includes(search.toLowerCase());
    const matchesStatus = filterStatus === "all" || job.status === filterStatus;
    return matchesSearch && matchesStatus;
  });

  // Group by status
  const jobsByStatus = STATUS_ORDER.reduce(
    (acc, status) => {
      acc[status] = filteredJobs.filter((j: Job) => j.status === status);
      return acc;
    },
    {} as Record<JobStatus, Job[]>
  );

  // Drag and drop mutation
  const updateStatusMutation = useMutation({
    mutationFn: ({ jobId, status }: { jobId: number; status: JobStatus }) =>
      jobsApi.transition(jobId, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const handleDragEnd = (result: DropResult) => {
    const { destination, source, draggableId } = result;

    if (!destination) return;
    if (
      destination.droppableId === source.droppableId &&
      destination.index === source.index
    ) return;

    const newStatus = destination.droppableId as JobStatus;
    const currentStatus = source.droppableId as JobStatus;

    // Validate transition
    const allowed = ALLOWED_TRANSITIONS[currentStatus];
    if (allowed && allowed.size > 0 && !allowed.has(newStatus)) {
      alert(`Cannot move from ${STATUS_LABELS[currentStatus]} to ${STATUS_LABELS[newStatus]}`);
      return;
    }

    const jobId = parseInt(draggableId, 10);
    updateStatusMutation.mutate({ jobId, status: newStatus });
  };

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="animate-pulse">Loading pipeline...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-12">
        <p className="text-destructive">Failed to load pipeline</p>
        <Button onClick={() => window.location.reload()}>Retry</Button>
      </div>
    );
  }

  return (
    <DragDropContext onDragEnd={handleDragEnd}>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">Pipeline</h1>
            <p className="text-muted-foreground mt-1">
              Drag and drop jobs between stages
            </p>
          </div>
          <div className="flex gap-2">
            <Button asChild>
              <a href="/jobs?new=1"><Plus className="h-4 w-4 mr-2" />New Job</a>
            </Button>
          </div>
        </div>

        {updateStatusMutation.error && <p role="alert" className="text-destructive">{updateStatusMutation.error.message}</p>}
        {/* Filters */}
        <div className="flex flex-col sm:flex-row gap-4">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              type="search"
              placeholder="Search jobs..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full h-10 pl-10 pr-4 rounded-md border border-input bg-background text-sm"
            />
          </div>
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value as JobStatus | "all")}
            className="h-10 px-4 rounded-md border border-input bg-background text-sm"
          >
            <option value="all">All Statuses</option>
            {STATUS_ORDER.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </select>
        </div>

        {/* Kanban Board */}
        <div className="overflow-x-auto pb-4">
          <div className="flex gap-4 min-w-max" style={{ minWidth: "100%" }}>
            {STATUS_ORDER.map((status) => (
              <Column
                key={status}
                status={status}
                jobs={jobsByStatus[status]}
                title={STATUS_LABELS[status]}
              />
            ))}
          </div>
        </div>

        {/* Legend */}
        <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
          {STATUS_ORDER.map((status) => (
            <span key={status} className="flex items-center gap-1">
              <StatusBadge status={status} />
              <span>{STATUS_LABELS[status]}</span>
            </span>
          ))}
        </div>
      </div>
    </DragDropContext>
  );
}