import { Slot } from "radix-ui";
import type { ComponentPropsWithoutRef } from "react";
import { cn } from "@/lib/utils";

export type ButtonVariant = "brand" | "secondary" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg" | "icon" | "icon-sm";

const base =
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-full text-sm font-medium whitespace-nowrap outline-none transition-[transform,box-shadow,background-color] duration-fast ease-out focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 active:translate-y-px motion-reduce:transition-none [&_svg]:size-4 [&_svg]:shrink-0";

const variants: Record<ButtonVariant, string> = {
  // Raised pill: vertical gradient, inner top highlight, darker bottom edge.
  brand:
    "bg-linear-to-b from-[color-mix(in_oklab,var(--brand)_82%,white)] to-brand text-brand-foreground shadow-[inset_0_1px_0_0_color-mix(in_oklab,var(--brand-foreground)_35%,transparent),0_3px_0_0_color-mix(in_oklab,var(--brand)_62%,black)] active:shadow-[inset_0_1px_0_0_color-mix(in_oklab,var(--brand-foreground)_35%,transparent),0_1px_0_0_color-mix(in_oklab,var(--brand)_62%,black)]",
  secondary:
    "border bg-background text-muted-foreground shadow-[0_3px_4px_-2px_color-mix(in_oklab,var(--foreground)_25%,transparent)] hover:text-foreground active:shadow-[0_1px_2px_-1px_color-mix(in_oklab,var(--foreground)_25%,transparent)]",
  ghost: "text-muted-foreground hover:bg-muted hover:text-foreground active:translate-y-0",
  danger:
    "bg-linear-to-b from-[color-mix(in_oklab,var(--danger)_82%,white)] to-danger text-danger-foreground shadow-[inset_0_1px_0_0_color-mix(in_oklab,var(--danger-foreground)_35%,transparent),0_3px_0_0_color-mix(in_oklab,var(--danger)_62%,black)] active:shadow-[inset_0_1px_0_0_color-mix(in_oklab,var(--danger-foreground)_35%,transparent),0_1px_0_0_color-mix(in_oklab,var(--danger)_62%,black)]",
};

const sizes: Record<ButtonSize, string> = {
  sm: "h-8 px-3",
  md: "h-9 px-4",
  lg: "h-10 px-5",
  icon: "size-9",
  "icon-sm": "size-8",
};

export function buttonStyles({ variant = "brand", size = "md", className }: { variant?: ButtonVariant; size?: ButtonSize; className?: string } = {}) {
  return cn(base, variants[variant], sizes[size], className);
}

export type ButtonProps = ComponentPropsWithoutRef<"button"> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  /** Render the child element (such as an anchor) with button styling. */
  asChild?: boolean;
};

export function Button({ variant, size, asChild = false, className, type = "button", ...props }: ButtonProps) {
  const Comp = asChild ? Slot.Root : "button";
  return <Comp data-variant={variant ?? "brand"} className={buttonStyles({ variant, size, className })} {...(asChild ? {} : { type })} {...props} />;
}
