"use client";

import dynamic from "next/dynamic";
import { Skeleton } from "./ui/skeleton";
import type { StoreSpec } from "@/lib/api";

const StoreHeatmapInner = dynamic(() => import("./store-heatmap-inner"), {
  ssr: false,
  loading: () => <Skeleton className="h-[280px] w-full rounded-2xl" />,
});

export function StoreHeatmap(props: {
  stores: StoreSpec[];
  selectedStore: string;
  onSelectStore: (storeId: string) => void;
}) {
  return <StoreHeatmapInner {...props} />;
}
