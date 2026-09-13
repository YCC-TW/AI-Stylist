import { useState } from 'react';
import { imageUrl } from '../api/clothingItems';
import type { ClothingItem } from '../types/clothing';

export function ClothingImage({ item }: { item: ClothingItem }) {
  const src = imageUrl(item);
  const [failedSrc, setFailedSrc] = useState<string>();
  return failedSrc === src
    ? <div className="image-placeholder" role="img" aria-label={`${item.name}: image unavailable`}>Image unavailable</div>
    : <img className="clothing-image" src={src} alt={item.name} onError={() => setFailedSrc(src)} />;
}
