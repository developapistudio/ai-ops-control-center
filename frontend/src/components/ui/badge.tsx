import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-semibold tracking-wide transition-colors focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2",
  {
    variants: {
      variant: {
        default: "border-transparent bg-primary text-primary-foreground",
        secondary: "border-border bg-secondary text-secondary-foreground",
        destructive: "border-rose-500/40 bg-rose-500/15 text-rose-300",
        outline: "border-border text-foreground",
        emerald: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
        sky: "border-sky-500/40 bg-sky-500/15 text-sky-300",
        amber: "border-amber-500/40 bg-amber-500/15 text-amber-300",
        rose: "border-rose-500/40 bg-rose-500/15 text-rose-300",
        zinc: "border-slate-600/60 bg-slate-700/40 text-slate-300",
        violet: "border-violet-500/40 bg-violet-500/15 text-violet-300",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
