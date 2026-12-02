"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  Kanban,
  Briefcase,
  FileText,
  Users,
  BarChart3,
  Settings,
  Bell,
  MessageSquare,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import Logo from "@/components/layout/logo";

const navigation = [
  { name: "Dashboard", href: "/", icon: LayoutDashboard },
  { name: "Pipeline", href: "/pipeline", icon: Kanban },
  { name: "Jobs", href: "/jobs", icon: Briefcase },
  { name: "Invoices", href: "/invoices", icon: FileText },
  { name: "Clients", href: "/clients", icon: Users },
  { name: "Messages", href: "/messages", icon: MessageSquare },
  { name: "Analytics", href: "/analytics", icon: BarChart3 },
];

export function Sidebar({ collapsed = false, onToggle, mobile = false, onNavigate }: {
  collapsed?: boolean;
  onToggle?: () => void;
  mobile?: boolean;
  onNavigate?: () => void;
}) {
  const pathname = usePathname();

  return (
    <aside
      className={cn(
        "border-r bg-card",
        mobile ? "h-full w-full" : "fixed inset-y-0 left-0 z-40 hidden transition-[width] duration-200 lg:block",
        !mobile && (collapsed ? "w-16" : "w-64")
      )}
    >
      <div className="flex h-full flex-col">
        {/* Logo */}
        <div className={cn("flex h-16 shrink-0 items-center justify-between border-b px-4", collapsed && "h-28 flex-col justify-center gap-2 px-2")}>
          {collapsed && (
            <Link href="/" onClick={onNavigate} aria-label="CRM Pipeline home">
              <Logo className="h-10 w-11 text-foreground" />
            </Link>
          )}
          {!collapsed && (
            <Link href="/" onClick={onNavigate} className="flex min-w-0 items-center space-x-2">
              <Logo className="h-10 w-11 shrink-0 text-foreground" />
              <span className="font-semibold text-lg">CRM Pipeline</span>
            </Link>
          )}
          {!mobile && <Button
            variant="ghost"
            size="icon"
            onClick={onToggle}
            className="h-8 w-8"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </Button>}
        </div>

        {/* Navigation */}
        <nav className={cn("min-h-0 flex-1 space-y-1 overflow-y-auto p-4", collapsed && "px-2")} aria-label="Main navigation">
          {navigation.map((item) => {
            const isActive = pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.name}
                href={item.href}
                onClick={onNavigate}
                aria-current={isActive ? "page" : undefined}
                aria-label={collapsed ? item.name : undefined}
                className={cn(
                  "flex items-center space-x-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-accent hover:text-accent-foreground",
                  collapsed && "justify-center space-x-0 px-2"
                )}
                title={collapsed ? item.name : undefined}
              >
                <item.icon className="h-5 w-5 flex-shrink-0" aria-hidden="true" />
                {!collapsed && <span>{item.name}</span>}
              </Link>
            );
          })}
        </nav>

        {/* Bottom */}
        <div className={cn("shrink-0 space-y-1 p-4", collapsed && "px-2")}>
          <div className={cn("flex px-3 py-2 text-muted-foreground", collapsed && "justify-center px-2")}>
            <span role="img" aria-label="Notifications (coming soon)" title="Notifications (coming soon)">
              <Bell className="h-5 w-5" aria-hidden="true" />
            </span>
          </div>
          <Link
            href="/settings"
            onClick={onNavigate}
            aria-label={collapsed ? "Settings" : undefined}
            title={collapsed ? "Settings" : undefined}
            className={cn(
              "flex items-center space-x-3 rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground",
              collapsed && "justify-center space-x-0 px-2"
            )}
          >
            <Settings className="h-5 w-5 flex-shrink-0" aria-hidden="true" />
            {!collapsed && <span>Settings</span>}
          </Link>
        </div>
      </div>
    </aside>
  );
}
