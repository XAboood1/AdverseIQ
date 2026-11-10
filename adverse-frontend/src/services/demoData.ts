import data from "../data/illustrations.json";
import { AnalysisResult, AnalysisStrategy } from "../types";
export const illustrationModes = data as unknown as Record<
  "warfarin" | "stjohnswort" | "serotonin",
  Record<AnalysisStrategy, AnalysisResult>
>;
export const illustrations = {
  warfarin: illustrationModes.warfarin.rapid,
  stjohnswort: illustrationModes.stjohnswort.mechanism,
  serotonin: illustrationModes.serotonin.hypothesis,
};
