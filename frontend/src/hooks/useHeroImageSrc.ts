"use client";

import { useCallback, useState } from "react";
import { useConstantsStore } from "@/hooks/useConstantsStore";

// Valve's CDN, reachable over HTTPS (cdn.dota2.com only answers on plain HTTP,
// which a browser on an HTTPS page would block).
const HERO_CDN_HOST = "https://cdn.cloudflare.steamstatic.com";

type HeroImageKind = "portraits" | "icons";

/**
 * Resolves the image source for a hero.
 *
 * Hero images are normally served from files baked into the build
 * (public/images/heroes). A hero released after the last image sync has no
 * local file yet, so when the local image fails to load this falls back to
 * the CDN path the backend stores for that hero.
 */
export function useHeroImageSrc(heroId: number, kind: HeroImageKind) {
    // Track which hero failed, not a bare flag: draft slots reuse the same
    // component instance for different heroes.
    const [failedHeroId, setFailedHeroId] = useState<number | null>(null);
    const localFailed = failedHeroId === heroId;

    const fetchConstants = useConstantsStore(state => state.fetchConstants);
    const remotePath = useConstantsStore(state => {
        if (!localFailed) return null;
        const hero = state.heroes.find(h => h.hero_id === heroId);
        return (kind === "portraits" ? hero?.image_url : hero?.icon_url) ?? null;
    });

    const onError = useCallback(() => {
        setFailedHeroId(heroId);
        // The fallback path comes from the hero list; make sure it is loaded.
        void fetchConstants();
    }, [heroId, fetchConstants]);

    if (localFailed && remotePath) {
        const cleanPath = remotePath.endsWith("?") ? remotePath.slice(0, -1) : remotePath;
        // unoptimized: load straight from the CDN instead of through Next's
        // image optimizer, which only accepts configured remote hosts.
        return { src: `${HERO_CDN_HOST}${cleanPath}`, unoptimized: true, onError };
    }

    return { src: `/images/heroes/${kind}/${heroId}.png`, unoptimized: false, onError };
}
