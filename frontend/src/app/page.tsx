import { Suspense } from "react";
import { Desk } from "@/components/features/forecast/desk";

export default function Page() {
  return (
    <Suspense>
      <Desk />
    </Suspense>
  );
}
