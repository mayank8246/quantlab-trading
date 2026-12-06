import { Suspense } from "react";
import { ResetForm } from "@/components/auth-form";
export const metadata = { title: "Reset password" };
export default function Page() { return <Suspense><ResetForm /></Suspense>; }
