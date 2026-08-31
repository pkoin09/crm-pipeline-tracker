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
import { Plus, Search, Filter, Edit, Trash2, Eye, ExternalLink } from "lucide-react";
import { cn, formatCurrency, formatDate } from "@/lib/utils";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { jobsApi, documentsApi, downloadDocument } from "@/lib/api";
import { Job, JobStatus } from "@/types/jobs";
import { JobForm } from "@/components/jobs/JobForm";

const STATUS_OPTIONS: { value: JobStatus | "all"; label: string }[] = [
  { value: "all", label: "All Statuses" },
  { value: "APPLIED", label: "Applied" },
  { value: "PROPOSED", label: "Proposed" },
  { value: "ACCEPTED", label: "Accepted" },
  { value: "ACTIVE", label: "Active" },
  { value: "COMPLETED", label: "Completed" },
  { value: "INVOICED", label: "Invoiced" },
  { value: "PAID", label: "Paid" },
  { value: "DENIED", label: "Denied" },
];

export default function JobsPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<JobStatus | "all">("all");
  const [page, setPage] = useState(1);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState<Job | null>(null);

  const { data: jobsData, isLoading, error, refetch } = useQuery({
    queryKey: ["jobs", search, statusFilter, page],
    queryFn: () =>
      jobsApi.list({
        search: search || undefined,
        status: statusFilter !== "all" ? statusFilter : undefined,
        page,
        page_size: 20,
        sort_by: "applied_date",
        sort_desc: true,
      }),
  });

  React.useEffect(() => {
    if (new URLSearchParams(window.location.search).get("new") === "1") setIsCreateDialogOpen(true);
  }, []);

  const documentMutation = useMutation({
    mutationFn: async ({ job, kind }: { job: Job; kind: "proposal" | "contract" }) => {
      await documentsApi[kind].generate(job.id);
      await downloadDocument(documentsApi[kind].download(job.id), `${kind}-job-${job.id}.pdf`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const createMutation = useMutation({
    mutationFn: jobsApi.create,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setIsCreateDialogOpen(false);
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<Job> }) => jobsApi.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setIsEditDialogOpen(false);
      setSelectedJob(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => jobsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setDeleteConfirm(null);
    },
  });

  const jobs = jobsData?.items || [];
  const totalPages = jobsData?.total_pages || 1;
  const total = jobsData?.total || 0;

  const handleEdit = (job: Job) => {
    updateMutation.reset();
    setSelectedJob(job);
    setIsEditDialogOpen(true);
  };

  const handleDelete = (job: Job) => {
    deleteMutation.reset();
    setDeleteConfirm(job);
  };

  const confirmDelete = () => {
    if (deleteConfirm) {
      deleteMutation.mutate(deleteConfirm.id);
    }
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
          <h1 className="text-3xl font-bold tracking-tight">Jobs</h1>
          <p className="text-muted-foreground mt-1">Manage your job applications and pipeline</p>
        </div>
        <Dialog open={isCreateDialogOpen} onOpenChange={(open) => { createMutation.reset(); setIsCreateDialogOpen(open); }}>
          <DialogTrigger asChild>
            <Button><Plus className="h-4 w-4 mr-2" />New Job</Button>
          </DialogTrigger>
          <DialogContent className="max-w-lg">
            <DialogHeader>
              <DialogTitle>Create New Job</DialogTitle>
            </DialogHeader>
            <JobForm
              onSubmit={createMutation.mutate}
              isLoading={createMutation.isPending}
              errorMessage={createMutation.error?.message}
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
                placeholder="Search jobs..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                className="pl-10"
              />
            </div>
            <Select value={statusFilter} onValueChange={(value) => { setStatusFilter(value as JobStatus | "all"); setPage(1); }}>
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

      {documentMutation.error && <p role="alert" className="text-destructive">{documentMutation.error.message}</p>}
      {/* Jobs Table */}
      <Card>
        <CardContent>
          {error ? <p role="alert" className="py-6 text-destructive">Could not load jobs: {error.message} <Button variant="link" onClick={() => refetch()}>Retry</Button></p> : jobs.length === 0 ? (
            <div className="py-12 text-center">
              <p className="text-muted-foreground">No jobs found</p>
              <Button variant="link" className="mt-2" onClick={() => { createMutation.reset(); setIsCreateDialogOpen(true); }}>
                Create your first job
              </Button>
            </div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Client</TableHead>
                      <TableHead>Title</TableHead>
                      <TableHead className="hidden md:table-cell">City</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Pay</TableHead>
                      <TableHead className="hidden lg:table-cell">Follow-up</TableHead>
                      <TableHead className="w-40">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {jobs.map((job: Job) => (
                      <TableRow key={job.id}>
                        <TableCell className="font-medium">{job.client}</TableCell>
                        <TableCell className="max-w-xs truncate">{job.title}</TableCell>
                        <TableCell className="hidden md:table-cell">{job.city || "—"}</TableCell>
                        <TableCell><StatusBadge status={job.status} /></TableCell>
                        <TableCell className="text-right font-mono">{formatCurrency(job.pay)}</TableCell>
                        <TableCell className="hidden lg:table-cell">
                          {job.follow_up_date ? formatDate(job.follow_up_date) : "—"}
                        </TableCell>
                        <TableCell>
                          <div className="flex items-center gap-2">
                            <Button variant="ghost" size="icon" onClick={() => handleEdit(job)} aria-label="Edit" title="Edit job">
                              <Edit className="h-4 w-4" />
                            </Button>
                            <Button variant="ghost" size="icon" onClick={() => handleDelete(job)} aria-label="Delete">
                              <Trash2 className="h-4 w-4 text-destructive" />
                            </Button>
                            <Button variant="outline" size="sm" asChild><a href={`/messages?job=${job.id}`}>Messages</a></Button>
                            <Button variant="outline" size="sm" disabled={documentMutation.isPending} onClick={() => documentMutation.mutate({ job, kind: "proposal" })}>Proposal PDF</Button>
                            <Button variant="outline" size="sm" disabled={documentMutation.isPending} onClick={() => documentMutation.mutate({ job, kind: "contract" })}>Contract PDF</Button>
                            {job.url && (
                              <a href={job.url} target="_blank" rel="noopener noreferrer" aria-label="Open URL">
                                <Button variant="ghost" size="icon"><ExternalLink className="h-4 w-4" /></Button>
                              </a>
                            )}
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
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page === 1}
                      onClick={() => setPage(page - 1)}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page === totalPages}
                      onClick={() => setPage(page + 1)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>

      {/* Edit Dialog */}
      <Dialog open={isEditDialogOpen} onOpenChange={setIsEditDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Edit Job</DialogTitle>
          </DialogHeader>
          {selectedJob && (
            <JobForm
              initialData={selectedJob}
              onSubmit={({ title, url, pay }) => updateMutation.mutate({ id: selectedJob.id, data: { title, url, pay } })}
              isLoading={updateMutation.isPending}
              errorMessage={updateMutation.error?.message}
              onClose={() => {
                setIsEditDialogOpen(false);
                setSelectedJob(null);
              }}
            />
          )}
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation */}
      <Dialog open={!!deleteConfirm} onOpenChange={() => setDeleteConfirm(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete Job</DialogTitle>
          </DialogHeader>
          <p className="py-4">
            Are you sure you want to delete <strong>{deleteConfirm?.title}</strong> for{" "}
            <strong>{deleteConfirm?.client}</strong>? This will mark it as DENIED.
          </p>
          {deleteMutation.error && <p role="alert" className="text-destructive">{deleteMutation.error.message}</p>}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteConfirm(null)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={confirmDelete} disabled={deleteMutation.isPending}>
              {deleteMutation.isPending ? "Deleting..." : "Delete"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}