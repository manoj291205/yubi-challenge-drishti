import { clsx } from "clsx";
import type { ComponentProps } from "react";
import { twMerge } from "tailwind-merge";

type ButtonProps = ComponentProps<"button"> & { variant?: "primary" | "accent" | "outline" | "quiet" };

export function Button({ variant = "outline", className, type = "button", ...props }: ButtonProps) {
  return <button type={type} className={twMerge(clsx("button", `button--${variant}`, className))} {...props} />;
}
