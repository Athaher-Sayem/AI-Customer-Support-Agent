import React, { useEffect, useId, useRef } from "react";
import { AlertTriangle, CheckCircle2, Info, Loader2, X } from "lucide-react";
import { cn } from "../../lib/cn";

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "outline";
type ButtonSize = "md" | "sm" | "icon";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
}

const buttonVariants: Record<ButtonVariant, string> = {
  primary:
    "border border-transparent bg-primary text-primary-ink shadow-elev1 hover:bg-primary-hover",
  secondary:
    "border border-transparent bg-primary-soft text-primary hover:bg-sunken",
  ghost: "border border-transparent bg-transparent text-ink hover:bg-sunken",
  danger: "border border-transparent bg-danger text-danger-ink hover:opacity-90",
  outline:
    "border border-line-strong bg-surface text-ink hover:border-ink-muted hover:bg-sunken",
};

const buttonSizes: Record<ButtonSize, string> = {
  md: "min-h-11 px-4 py-2 text-sm",
  sm: "min-h-10 px-3 py-1.5 text-sm",
  icon: "h-11 w-11 p-0",
};

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "primary", size = "md", loading = false, disabled, children, ...props }, ref) => (
    <button
      ref={ref}
      type={props.type ?? "button"}
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-control font-medium tracking-[-0.01em]",
        "transition-[background-color,border-color,color,box-shadow,transform] duration-fast ease-brand",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-canvas",
        "disabled:cursor-not-allowed disabled:opacity-45 disabled:shadow-none",
        buttonVariants[variant],
        buttonSizes[size],
        className,
      )}
      {...props}
    >
      {loading ? <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" strokeWidth={1.75} /> : null}
      {children}
    </button>
  ),
);
Button.displayName = "Button";

const fieldClasses =
  "w-full rounded-control border border-line-strong bg-surface px-3 text-base text-ink placeholder:text-ink-muted transition-[border-color,box-shadow] duration-fast hover:border-ink-muted focus:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-1 focus-visible:ring-offset-canvas disabled:cursor-not-allowed disabled:bg-sunken disabled:opacity-60";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input ref={ref} className={cn("min-h-11 py-2", fieldClasses, className)} {...props} />
  ),
);
Input.displayName = "Input";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => (
  <textarea ref={ref} className={cn("min-h-24 py-2 leading-relaxed", fieldClasses, className)} {...props} />
));
Textarea.displayName = "Textarea";

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, children, ...props }, ref) => (
  <select ref={ref} className={cn("min-h-11 py-2 pr-8", fieldClasses, className)} {...props}>
    {children}
  </select>
));
Select.displayName = "Select";

export function Label({
  children,
  htmlFor,
  className,
  ...props
}: React.LabelHTMLAttributes<HTMLLabelElement>) {
  return (
    <label htmlFor={htmlFor} className={cn("mb-1.5 block text-sm font-medium text-ink", className)} {...props}>
      {children}
    </label>
  );
}

type BadgeVariant = "default" | "primary" | "success" | "danger" | "warning" | "info" | "outline";

const badgeVariants: Record<BadgeVariant, string> = {
  default: "border-line bg-sunken text-ink",
  primary: "border-transparent bg-primary-soft text-primary",
  success: "border-transparent bg-success-soft text-success",
  danger: "border-transparent bg-danger-soft text-danger",
  warning: "border-transparent bg-accent-soft text-accent-ink",
  info: "border-transparent bg-info-soft text-info",
  outline: "border-line-strong bg-surface text-ink-muted",
};

export function Badge({
  children,
  variant = "default",
  className,
}: {
  children: React.ReactNode;
  variant?: BadgeVariant;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-xs border px-1.5 py-0.5 font-mono text-[10px] font-medium leading-4 tracking-[0.02em]",
        badgeVariants[variant],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function Card({
  children,
  className,
  tone = "default",
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { tone?: "default" | "flat" | "sunken" }) {
  const toneClass =
    tone === "flat"
      ? "border border-transparent bg-surface"
      : tone === "sunken"
        ? "border border-transparent bg-sunken"
        : "border border-line bg-surface";
  return (
    <div className={cn("rounded-card p-6", toneClass, className)} {...props}>
      {children}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cn("animate-pulse rounded-control bg-sunken", className)} />;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-card border border-dashed border-line-strong bg-surface px-6 py-10 text-center">
      {icon ? <div className="text-ink-muted">{icon}</div> : null}
      <h3 className="font-display text-lg font-semibold text-ink">{title}</h3>
      {description ? <p className="max-w-sm text-sm text-ink-muted">{description}</p> : null}
      {action}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  meta,
  className,
}: {
  title: React.ReactNode;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  meta?: React.ReactNode;
  className?: string;
}) {
  return (
    <header className={cn("flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5", className)}>
      <div className="min-w-0">
        {meta ? <div className="mb-2 flex items-center gap-2 font-mono text-[11px] text-ink-muted">{meta}</div> : null}
        <h1 className="font-display text-3xl font-bold leading-tight tracking-[-0.03em] text-ink">{title}</h1>
        {description ? <p className="mt-1.5 max-w-2xl text-sm text-ink-muted">{description}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}

export function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-flex items-center rounded-xs border border-line bg-surface px-1.5 py-0.5 font-mono text-[10px] leading-4 text-ink-muted">
      {children}
    </kbd>
  );
}

export function CodeBlock({
  children,
  className,
  ...props
}: React.HTMLAttributes<HTMLPreElement>) {
  return (
    <pre
      className={cn(
        "overflow-x-auto rounded-control border border-line bg-sunken px-3 py-2 font-mono text-xs leading-relaxed text-ink",
        className,
      )}
      {...props}
    >
      {children}
    </pre>
  );
}

const noticeTones = {
  info: { border: "border-info", bg: "bg-info-soft", icon: <Info aria-hidden="true" className="h-4 w-4 text-info" strokeWidth={1.75} /> },
  success: { border: "border-success", bg: "bg-success-soft", icon: <CheckCircle2 aria-hidden="true" className="h-4 w-4 text-success" strokeWidth={1.75} /> },
  warning: { border: "border-accent", bg: "bg-accent-soft", icon: <AlertTriangle aria-hidden="true" className="h-4 w-4 text-accent-ink" strokeWidth={1.75} /> },
  danger: { border: "border-danger", bg: "bg-danger-soft", icon: <AlertTriangle aria-hidden="true" className="h-4 w-4 text-danger" strokeWidth={1.75} /> },
} as const;

export function Notice({
  tone = "info",
  children,
  className,
  role,
}: {
  tone?: keyof typeof noticeTones;
  children: React.ReactNode;
  className?: string;
  role?: "alert" | "status";
}) {
  const style = noticeTones[tone];
  return (
    <div
      role={role ?? (tone === "danger" ? "alert" : "status")}
      className={cn("flex items-start gap-2.5 rounded-control border-l-2 px-3.5 py-2.5 text-sm text-ink", style.border, style.bg, className)}
    >
      <span className="mt-0.5 shrink-0">{style.icon}</span>
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}

function useFocusTrap(open: boolean, onClose: () => void) {
  const containerRef = useRef<HTMLDivElement>(null);
  const previousActive = useRef<HTMLElement | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    previousActive.current = document.activeElement as HTMLElement | null;
    const container = containerRef.current;
    if (!container) return;
    const focusable = () =>
      Array.from(
        container.querySelectorAll<HTMLElement>(
          'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      ).filter((el) => el.offsetParent !== null || el === document.activeElement);
    const first = focusable()[0];
    (first ?? container).focus();

    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key === "Tab") {
        const items = focusable();
        if (items.length === 0) {
          event.preventDefault();
          return;
        }
        const firstEl = items[0];
        const lastEl = items[items.length - 1];
        if (event.shiftKey && document.activeElement === firstEl) {
          event.preventDefault();
          lastEl.focus();
        } else if (!event.shiftKey && document.activeElement === lastEl) {
          event.preventDefault();
          firstEl.focus();
        }
      }
    };
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("keydown", handleKey);
      previousActive.current?.focus?.();
    };
  }, [open]);

  return containerRef;
}

export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
  className,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  className?: string;
}) {
  const titleId = useId();
  const containerRef = useFocusTrap(open, onClose);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-[var(--overlay)] animate-fade-in" onClick={onClose} aria-hidden="true" />
      <div
        ref={containerRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={cn(
          "relative z-10 w-full max-w-lg rounded-overlay border border-line bg-surface-raised p-6 shadow-elev3 animate-scale-in focus-visible:outline-none",
          className,
        )}
      >
        <div className="mb-5 flex items-start justify-between gap-4 border-b border-line pb-4">
          <h2 id={titleId} className="font-display text-xl font-semibold tracking-tight text-ink">
            {title}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-control text-ink-muted transition-colors duration-fast hover:bg-sunken hover:text-ink"
          >
            <X aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
          </button>
        </div>
        <div>{children}</div>
        {footer ? <div className="mt-6 flex justify-end gap-2 border-t border-line pt-4">{footer}</div> : null}
      </div>
    </div>
  );
}

export function Drawer({
  open,
  onClose,
  title,
  children,
  footer,
  widthClass = "max-w-[480px]",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  widthClass?: string;
}) {
  const titleId = useId();
  const containerRef = useFocusTrap(open, onClose);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-[var(--overlay)] animate-fade-in" onClick={onClose} aria-hidden="true" />
      <div
        ref={containerRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={cn(
          "relative z-10 flex h-full w-full flex-col border-l border-line bg-surface-raised shadow-elev3 animate-sheet-in focus-visible:outline-none",
          widthClass,
        )}
      >
        <div className="flex items-center justify-between gap-3 border-b border-line px-6 py-4">
          <h2 id={titleId} className="font-display text-xl font-semibold tracking-tight text-ink">
            {title}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close panel"
            className="flex h-11 w-11 items-center justify-center rounded-control text-ink-muted transition-colors duration-fast hover:bg-sunken hover:text-ink"
          >
            <X aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
        {footer ? <div className="border-t border-line bg-surface px-6 py-4">{footer}</div> : null}
      </div>
    </div>
  );
}

export function SegmentedControl<T extends string>({
  options,
  value,
  onChange,
  ariaLabel,
}: {
  options: { value: T; label: React.ReactNode }[];
  value: T;
  onChange: (value: T) => void;
  ariaLabel?: string;
}) {
  return (
    <div role="group" aria-label={ariaLabel} className="inline-flex rounded-control border border-line bg-sunken p-0.5">
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.value)}
            className={cn(
              "min-h-9 rounded-xs px-3 py-1 text-sm font-medium transition-[background-color,color,box-shadow] duration-fast",
              active ? "bg-surface text-ink shadow-elev1" : "text-ink-muted hover:text-ink",
            )}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

export function Switch({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={() => onChange(!checked)}
      className={cn(
        "relative inline-flex h-6 w-11 items-center rounded-full border transition-[background-color,border-color] duration-fast",
        checked ? "border-primary bg-primary" : "border-line-strong bg-sunken",
      )}
    >
      <span
        className={cn(
          "inline-block h-4 w-4 rounded-full bg-surface shadow-elev1 transition-transform duration-fast ease-brand",
          checked ? "translate-x-[22px]" : "translate-x-[3px]",
        )}
      />
    </button>
  );
}

export function Progress({ value, label }: { value: number; label?: string }) {
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(clamped)}
      aria-label={label ?? "Progress"}
      className="h-1.5 w-full overflow-hidden rounded-full bg-sunken"
    >
      <div
        className="h-full w-full origin-left rounded-full bg-primary transition-transform duration-base ease-brand"
        style={{ transform: `scaleX(${clamped / 100})` }}
      />
    </div>
  );
}
