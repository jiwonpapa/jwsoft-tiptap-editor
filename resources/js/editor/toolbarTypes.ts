import { type MediaEmbedOptions } from "@/editor/mediaEmbed";
import type { Editor } from "@tiptap/core";

export const TOOLBAR_PROFILES = ["minimal", "standard", "full"] as const;

export type ToolbarProfile = (typeof TOOLBAR_PROFILES)[number];

export interface ToolbarOptions {
  editor: Editor;
  profile: ToolbarProfile;
  imageUpload: boolean;
  imageEditor: boolean;
  imageMaxSizeMb: number;
  mediaEmbed: boolean;
  mediaOptions: MediaEmbedOptions;
  videoUpload: boolean;
  videoMaxSizeMb: number;
  smartCards: boolean;
  locale?: string;
}

export function normalizeToolbarProfile(value: unknown): ToolbarProfile {
  return TOOLBAR_PROFILES.includes(value as ToolbarProfile)
    ? (value as ToolbarProfile)
    : "standard";
}
