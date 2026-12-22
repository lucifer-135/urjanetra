import type { ComponentProps } from "react";

const VARIANTS = {
  /** The one action a screen or a panel is for. */
  primary:
    "border-field bg-field text-paper not-disabled:hover:border-forest not-disabled:hover:bg-forest",
  secondary:
    "border-rule bg-paper text-forest not-disabled:hover:border-lichen not-disabled:hover:bg-mist",
  /** Refusing or undoing something. */
  danger: "border-brick bg-paper text-brick not-disabled:hover:bg-brick/5",
} as const;

type ButtonProps = ComponentProps<"button"> & { variant?: keyof typeof VARIANTS };

export function Button({ variant = "secondary", className = "", ...props }: ButtonProps) {
  return (
    <button
      type="button"
      className={`min-h-11 rounded-control border px-4 py-2 font-medium disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant]} ${className}`}
      {...props}
    />
  );
}
