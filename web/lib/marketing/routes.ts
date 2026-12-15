export const MARKETING_ROUTES = [
  "/", "/product", "/features", "/how-it-works", "/historical-replay",
  "/research-methodology", "/faq", "/access", "/learn", "/roadmap", "/privacy",
  "/terms", "/risk-disclosure",
] as const;

export function isMarketingPath(pathname: string): boolean {
  const path = pathname === "/" ? pathname : pathname.replace(/\/$/, "");
  return MARKETING_ROUTES.some((route) => route === path);
}

export const MARKETING_NAV = [
  { href: "/product", label: "Product" },
  { href: "/features", label: "Features" },
  { href: "/how-it-works", label: "How it works" },
  { href: "/roadmap", label: "Roadmap" },
  { href: "/learn", label: "Learn" },
] as const;
