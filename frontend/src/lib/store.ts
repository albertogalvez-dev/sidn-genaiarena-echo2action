"use client";

import { create } from "zustand";
import type { BrandFilter, ChannelFilter, RetailFamilyFilter } from "./types";

/**
 * Estado global ligero del shell: marca actual + ventana temporal + filtros
 * de canal y familia retail (Granada MVP).
 */
type AppState = {
  brand: BrandFilter;
  channel: ChannelFilter;
  retailFamily: RetailFamilyFilter;
  days: number;
  setBrand: (b: BrandFilter) => void;
  setChannel: (c: ChannelFilter) => void;
  setRetailFamily: (f: RetailFamilyFilter) => void;
  setDays: (d: number) => void;
};

export const useAppStore = create<AppState>((set) => ({
  brand: "all",
  channel: "physical_store",
  retailFamily: "all",
  days: 365,
  setBrand: (brand) => set({ brand }),
  setChannel: (channel) =>
    set((state) => ({
      channel,
      retailFamily: channel === "physical_store" ? state.retailFamily : "all",
    })),
  setRetailFamily: (retailFamily) => set({ retailFamily }),
  setDays: (days) => set({ days }),
}));
