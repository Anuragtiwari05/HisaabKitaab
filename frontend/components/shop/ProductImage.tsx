"use client";

// shop/ProductImage.tsx
// Job of this file: the picture of a product or category.
//   - With a photo: the photo, filling a square, on the light yellow. A picture saved in the
//     database (uploaded, drawn with AI or from Pexels) comes first; if there is none, a
//     picture file from the website's images folder is used (see app/static_images.py).
//     It loads lazily (only when it is near the screen) and has a fixed size,
//     so the page does not jump while photos arrive.
//   - Without a photo (or if it fails to load): a clean tile with the first
//     letter of the name, on the same leaf-light colour. Never an emoji.
// The picture is decoration (the name is written next to it), so it has no alt text.

import { useState } from "react";
import { imageUrl } from "@/lib/api";

export default function ProductImage({
  imageId,
  src,
  name,
  className = "",
  grey = false,
  letterSize = "text-3xl",
}: {
  imageId: number | null | undefined;
  /** A picture file in the images folder, used when there is no database picture. */
  src?: string | null;
  name: string;
  /** Size and shape, for example "size-14 rounded-full". The default is a full width square. */
  className?: string;
  /** True for an item that is out of stock: the picture turns grey. */
  grey?: boolean;
  /** Size of the letter on the fallback tile. */
  letterSize?: string;
}) {
  // If the photo cannot be loaded, show the letter tile instead
  const [failed, setFailed] = useState(false);
  const url = imageId != null ? imageUrl(imageId) : (src ?? null);
  const showPhoto = url !== null && !failed;

  return (
    <span
      aria-hidden="true"
      className={`relative flex aspect-square items-center justify-center overflow-hidden bg-leaf-light ${className}`}
    >
      {showPhoto ? (
        // eslint-disable-next-line @next/next/no-img-element -- a static export cannot use the image optimizer
        <img
          src={url}
          alt=""
          loading="lazy"
          decoding="async"
          onError={() => setFailed(true)}
          className={`size-full object-cover ${grey ? "opacity-60 grayscale" : ""}`}
        />
      ) : (
        <span className={`font-bold text-action ${letterSize} ${grey ? "opacity-50" : ""}`}>
          {name.trim().charAt(0).toUpperCase() || "?"}
        </span>
      )}
    </span>
  );
}
