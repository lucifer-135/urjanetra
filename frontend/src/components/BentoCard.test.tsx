import { render, screen } from "@testing-library/react";
import { Zap } from "lucide-react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { BentoCard } from "./BentoCard";

describe("BentoCard", () => {
  it("is a titled section when it opens nothing", () => {
    render(
      <BentoCard title="Today" icon={Zap}>
        <p>Body</p>
      </BentoCard>,
    );
    expect(screen.getByRole("region", { name: "Today" })).toHaveTextContent("Body");
    expect(screen.queryByRole("link")).toBeNull();
  });

  it("opens its screen from anywhere on the card, and says where it goes", () => {
    render(
      <MemoryRouter>
        <BentoCard title="Energy per tonne" icon={Zap} to="/energy" opens="Energy">
          <p>855 kWh per tonne</p>
        </BentoCard>
      </MemoryRouter>,
    );
    const link = screen.getByRole("link", { name: "Energy per tonne: open Energy" });
    expect(link).toHaveAttribute("href", "/energy");
    expect(screen.getByText("Open Energy")).toBeInTheDocument();
  });
});
