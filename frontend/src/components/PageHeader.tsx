import type { ReactNode } from "react";
import { useLocation } from "react-router";
import { pageGuide } from "../app/Navigation";

type PageHeaderProps = {
  title: ReactNode;
  /** What the screen is for; the screen's own line from the menu data by default. */
  description?: ReactNode;
  /** The page's own controls, such as a date picker, on the right of the title. */
  actions?: ReactNode;
};

/**
 * The top of every screen: its title, one line on what it is for, and its controls. Pages draw it
 * before their data arrives, so opening a screen never shows a blank page.
 */
export function PageHeader({ title, description, actions }: PageHeaderProps) {
  const { pathname } = useLocation();
  const purpose = description ?? pageGuide(pathname)?.purpose;
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-x-8 gap-y-4 md:mb-8">
      <div className="min-w-0">
        <h1 className="font-display text-[26px] leading-8 font-semibold tracking-[-0.01em] text-balance md:text-[34px] md:leading-10">
          {title}
        </h1>
        {purpose !== undefined && (
          <p className="mt-1.5 max-w-[72ch] text-lichen print:hidden">{purpose}</p>
        )}
      </div>
      {actions !== undefined && (
        <div className="flex flex-wrap items-end gap-3 print:hidden">{actions}</div>
      )}
    </header>
  );
}
