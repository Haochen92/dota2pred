"use client";

import React from "react";
import Image from "next/image";
import { Flex } from "@mantine/core";
import { useHeroImageSrc } from "@/hooks/useHeroImageSrc";

type HeroIconProps = {
    hero_id: number
    hero_name?: string
    minHeight?: number
    minWidth?: number
}

function HeroIcon ({hero_id, hero_name, minHeight, minWidth } : HeroIconProps) {
    const image = useHeroImageSrc(hero_id, "portraits");

    return (
    <Flex
        justify='center'
        align='center'
        w='100%'
        h='100%'
        mih={minHeight || 0}
        miw={minWidth || 0}
        pos='relative'
    >
        <Image
            fill={true}
            sizes="128px"
            src={image.src}
            unoptimized={image.unoptimized}
            onError={image.onError}
            alt={hero_name ? `${hero_name}.png` : `${hero_id}.png`}
            style={{objectFit:"cover"}}
        />
    </Flex>
    )
}

export default React.memo(HeroIcon);
