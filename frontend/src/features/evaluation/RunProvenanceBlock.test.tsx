import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { RunProvenance } from "@shared/api/contracts";

import { RunProvenanceBlock } from "./RunProvenanceBlock";

const provenance = (overrides: Partial<RunProvenance> = {}): RunProvenance => ({
  artifact: "predictive_accuracy_20260730T115119Z.json",
  study: "predictive_accuracy",
  commit: "abc1234",
  reproducible: true,
  seed: 20260801,
  startedUtc: "20260730T115119Z",
  durationSeconds: 1428,
  dataset: {
    name: "junyi_2015_chang",
    rows: 25925992,
    problemLogSha256: "a7c99ede1f9b19648fdcd953b6ca0b02",
    reducedParquetSha256: "67f77fb60fb968eb21e467b549da335e",
    reducedByCommit: "2a76e12172b0e68cfef74ae41197e7f3",
  },
  ...overrides,
});

describe("RunProvenanceBlock", () => {
  it("shows the commit and seed, so a result can be reproduced", () => {
    render(<RunProvenanceBlock provenance={provenance()} />);

    expect(screen.getByText("abc1234")).toBeInTheDocument();
    expect(screen.getByText("20260801")).toBeInTheDocument();
  });

  it("reads the compact timestamp as a date", () => {
    render(<RunProvenanceBlock provenance={provenance()} />);
    expect(screen.getByText("2026-07-30 11:51 UTC")).toBeInTheDocument();
  });

  it("warns when the run came from a modified tree, rather than showing the commit alone", () => {
    render(<RunProvenanceBlock provenance={provenance({ commit: "abc1234-dirty", reproducible: false })} />);

    expect(screen.getByText(/will not reproduce them exactly/i)).toBeInTheDocument();
  });

  it("says nothing about reproducibility when the tree was clean", () => {
    render(<RunProvenanceBlock provenance={provenance()} />);
    expect(screen.queryByText(/will not reproduce/i)).not.toBeInTheDocument();
  });

  it("names the artifact so the file behind the figures can be opened", () => {
    render(<RunProvenanceBlock provenance={provenance()} />);
    expect(screen.getByText("predictive_accuracy_20260730T115119Z.json")).toBeInTheDocument();
  });
});
