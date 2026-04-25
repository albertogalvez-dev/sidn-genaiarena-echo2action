"use client";

import {
  LayoutDashboard,
  Lightbulb,
  PanelLeftClose,
  PanelLeftOpen,
  Table2,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { cn } from "@/lib/utils";
import { useAppStore } from "@/lib/store";
import {
  BRAND_OPTIONS,
  CHANNEL_OPTIONS,
  DATE_WINDOW_OPTIONS,
  RETAIL_FAMILY_OPTIONS,
} from "@/lib/fallback-data";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type {
  ChannelFilter,
  RetailFamilyFilter,
} from "@/lib/types";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/insights", label: "Insights", icon: Lightbulb },
  { href: "/review-explorer", label: "Explorer", icon: Table2 },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const {
    brand,
    setBrand,
    channel,
    setChannel,
    retailFamily,
    setRetailFamily,
    days,
    setDays,
  } = useAppStore();

  return (
    <div className="flex min-h-screen w-full bg-[var(--background)]">
      {/* Sidebar */}
      <aside
        className={cn(
          "sticky top-0 hidden h-screen shrink-0 flex-col border-r border-[var(--border)] bg-[var(--card)] px-3 py-4 md:flex",
          collapsed ? "w-16" : "w-56",
        )}
      >
        <div
          className={cn(
            "mb-5 flex items-center gap-2",
            collapsed ? "flex-col" : "justify-between",
          )}
        >
          <Link
            href="/"
            className={cn(
              "flex items-center gap-2",
              collapsed && "justify-center",
            )}
            aria-label="ECHO2ACTION"
          >
            <Image
              src="/echo2action-logo.svg"
              alt=""
              width={32}
              height={32}
              priority
              className="h-8 w-8 shrink-0"
            />
            {!collapsed ? (
              <span className="text-sm font-semibold tracking-tight text-[var(--foreground)]">
                ECHO<span className="text-[var(--accent)]">2</span>ACTION
              </span>
            ) : null}
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="flex h-7 w-7 items-center justify-center rounded-md text-[var(--muted-foreground)] transition hover:bg-[var(--muted)] hover:text-[var(--foreground)]"
            aria-label={collapsed ? "Expandir menú" : "Colapsar menú"}
            title={collapsed ? "Expandir menú" : "Colapsar menú"}
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" />
            ) : (
              <PanelLeftClose className="h-4 w-4" />
            )}
          </button>
        </div>

        <nav className="flex flex-col gap-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium transition",
                  collapsed && "justify-center",
                  active
                    ? "bg-[var(--accent-soft)] text-[var(--accent-strong)]"
                    : "text-[var(--muted-foreground)] hover:bg-[var(--muted)] hover:text-[var(--foreground)]",
                )}
                aria-current={active ? "page" : undefined}
                title={collapsed ? item.label : undefined}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed ? item.label : null}
              </Link>
            );
          })}
        </nav>
      </aside>

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--background)]/95 px-6 backdrop-blur">
          <div className="flex items-center gap-3">
            <Link
              href="/"
              className="flex items-center gap-2 text-sm font-semibold tracking-tight md:hidden"
            >
              <Image src="/echo2action-logo.svg" alt="" width={24} height={24} />
              ECHO<span className="text-[var(--accent)]">2</span>ACTION
            </Link>
            <Select value={brand} onValueChange={(v) => setBrand(v as typeof brand)}>
              <SelectTrigger ariaLabel="Marca" className="min-w-[12rem]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {BRAND_OPTIONS.map((b) => (
                  <SelectItem key={b.value} value={b.value}>
                    {b.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select
              value={channel}
              onValueChange={(v) => setChannel(v as ChannelFilter)}
            >
              <SelectTrigger ariaLabel="Canal" className="min-w-[11rem]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {CHANNEL_OPTIONS.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {channel === "physical_store" ? (
              <Select
                value={retailFamily}
                onValueChange={(v) =>
                  setRetailFamily(v as RetailFamilyFilter)
                }
              >
                <SelectTrigger
                  ariaLabel="Red de tiendas"
                  className="min-w-[10rem]"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {RETAIL_FAMILY_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            ) : null}
            <Select
              value={String(days)}
              onValueChange={(v) => setDays(Number(v))}
            >
              <SelectTrigger ariaLabel="Ventana temporal" className="min-w-[10rem]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {DATE_WINDOW_OPTIONS.map((d) => (
                  <SelectItem key={d.value} value={String(d.value)}>
                    {d.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex items-center gap-3">
            <div
              className="flex h-9 w-9 items-center justify-center rounded-full bg-[var(--muted)] text-xs font-semibold text-[var(--muted-foreground)]"
              aria-label="Usuario"
              title="Usuario demo"
            >
              AL
            </div>
          </div>
        </header>

        <main className="relative mx-auto flex w-full max-w-[1400px] flex-1 flex-col gap-6 px-6 py-6">
          {children}
        </main>
      </div>
    </div>
  );
}
