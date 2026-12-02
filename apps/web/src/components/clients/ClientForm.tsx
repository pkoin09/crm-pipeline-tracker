"use client";

import * as React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { DialogFooter } from "@/components/ui/dialog";

const clientSchema = z.object({
  name: z.string().trim().min(1, "Name is required"),
  city: z.string().optional(),
  state: z.string().optional(),
  country: z.string().default("USA"),
  address: z.string().optional(),
  postal_code: z.string().optional(),
  email: z.string().trim().email("Invalid email").optional().or(z.literal("")),
  phone: z.string().optional(),
  contact: z.string().optional(),
});

export type ClientFormData = z.infer<typeof clientSchema>;

interface ClientFormProps {
  initialData?: Partial<ClientFormData> & { id?: number };
  onSubmit: (data: ClientFormData) => void;
  isLoading?: boolean;
  errorMessage?: string;
  onClose: () => void;
}

export function ClientForm({ initialData, onSubmit, isLoading, errorMessage, onClose }: ClientFormProps) {
  const form = useForm<ClientFormData>({
    resolver: zodResolver(clientSchema),
    defaultValues: {
      name: initialData?.name || "",
      city: initialData?.city || "",
      state: initialData?.state || "",
      country: initialData?.country || "USA",
      address: initialData?.address || "",
      postal_code: initialData?.postal_code || "",
      email: initialData?.email || "",
      phone: initialData?.phone || "",
      contact: initialData?.contact || "",
    },
  });

  const handleSubmit = (data: ClientFormData) => {
    const cleanData = {
      ...data,
      email: data.email || "",
      phone: data.phone || "",
      city: data.city || "",
      state: data.state || "",
      address: data.address || "",
      postal_code: data.postal_code || "",
      contact: data.contact || "",
    };
    onSubmit(cleanData);
  };

  return (
    <form onSubmit={form.handleSubmit(handleSubmit)} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="name">Name *</Label>
        <Input
          id="name"
          placeholder="Client name"
          {...form.register("name")}
        />
        {form.formState.errors.name && (
          <p className="text-sm text-destructive">{form.formState.errors.name.message}</p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="contact">Contact Person</Label>
        <Input
          id="contact"
          placeholder="Primary contact"
          {...form.register("contact")}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            placeholder="client@example.com"
            {...form.register("email")}
          />
          {form.formState.errors.email && (
            <p className="text-sm text-destructive">{form.formState.errors.email.message}</p>
          )}
        </div>
        <div className="space-y-2">
          <Label htmlFor="phone">Phone</Label>
          <Input
            id="phone"
            type="tel"
            placeholder="+1 (555) 123-4567"
            {...form.register("phone")}
          />
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="address">Address</Label>
        <Input
          id="address"
          placeholder="123 Main St"
          {...form.register("address")}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="space-y-2">
          <Label htmlFor="city">City</Label>
          <Input
            id="city"
            placeholder="San Francisco"
            {...form.register("city")}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="state">State</Label>
          <Input
            id="state"
            placeholder="CA"
            {...form.register("state")}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="postal_code">Postal Code</Label>
          <Input
            id="postal_code"
            placeholder="94105"
            {...form.register("postal_code")}
          />
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="country">Country</Label>
        <Input
          id="country"
          placeholder="USA"
          {...form.register("country")}
        />
      </div>

      {errorMessage && <p role="alert" className="text-sm text-destructive">{errorMessage}</p>}

      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose} disabled={isLoading}>
          Cancel
        </Button>
        <Button type="submit" disabled={isLoading}>
          {isLoading ? "Saving..." : initialData?.id ? "Update Client" : "Create Client"}
        </Button>
      </DialogFooter>
    </form>
  );
}