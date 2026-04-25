import { Suspense } from "react";
import { StoreWorkspace } from "@/components/store-workspace";
import { Skeleton } from "@/components/ui/states";

type StorePageProps = {
  params: Promise<{ store_id: string }>;
};

export default async function StorePage({ params }: StorePageProps) {
  const { store_id } = await params;
  const storeId = decodeURIComponent(store_id);

  return (
    <Suspense fallback={<Skeleton className="h-[520px] w-full" />}>
      <StoreWorkspace storeId={storeId} />
    </Suspense>
  );
}
