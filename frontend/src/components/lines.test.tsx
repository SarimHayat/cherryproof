import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { Lines } from "./Lines";

it("puts a bullet next to its words and leaves other lines as they are", () => {
  const { container } = render(<Lines text={"What I did\n\n• Built reports\n- SQL - and Python"} />);
  expect(screen.getByText("Built reports")).toBeVisible();
  expect(screen.getByText("SQL - and Python")).toBeVisible();
  expect(screen.getByText("What I did")).toBeVisible();
  expect(container.querySelectorAll("p")).toHaveLength(4);
});

it("does not take a minus or a date for a bullet", () => {
  render(<Lines text={"-5 degrees\n2019 - 2021"} />);
  expect(screen.getByText("-5 degrees")).toBeVisible();
  expect(screen.getByText("2019 - 2021")).toBeVisible();
});
