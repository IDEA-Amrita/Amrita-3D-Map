"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame, type ThreeEvent } from "@react-three/fiber";
import * as THREE from "three";
import { getCategoryPlaces } from "@/lib/categories";
import { CATEGORY_META, type BuildingMeta, type FilterCategory } from "@/types/campus";

interface CategoryHighlightsProps {
  buildings: BuildingMeta[];
  activeCategory: FilterCategory;
  selectedId: string | null;
  debugMode: boolean;
  isNight: boolean;
  onSelect: (building: BuildingMeta) => void;
}

export default function CategoryHighlights({
  buildings,
  activeCategory,
  selectedId,
  debugMode,
  isNight,
  onSelect,
}: CategoryHighlightsProps) {
  const ringMatRefs = useRef<Array<THREE.MeshBasicMaterial | null>>([]);
  const beaconRefs = useRef<Array<THREE.Mesh | null>>([]);
  const hoveredRef = useRef(false);

  const places = useMemo(
    () => getCategoryPlaces(buildings, activeCategory),
    [buildings, activeCategory],
  );

  useEffect(() => {
    return () => {
      if (hoveredRef.current) {
        hoveredRef.current = false;
        document.body.style.cursor = "auto";
      }
    };
  }, []);

  useFrame(({ clock }) => {
    if (activeCategory === "all" || debugMode) {
      return;
    }
    const t = clock.getElapsedTime();
    for (let i = 0; i < places.length; i++) {
      const place = places[i];
      const isSelected = place.id === selectedId;
      const pulse = 0.5 + 0.5 * Math.sin(t * 2.8 + i * 0.7);
      const ringMat = ringMatRefs.current[i];
      if (ringMat) {
        ringMat.opacity = isSelected ? 0.96 : 0.72 + pulse * 0.24;
      }
      const beacon = beaconRefs.current[i];
      if (beacon) {
        const baseY = place.center[1] + Math.max(place.heightM, 6) + 7;
        beacon.position.y = baseY + Math.sin(t * 2.4 + i * 0.9) * 1.4;
        beacon.rotation.y = t * 1.25 + i * 0.4;
      }
    }
  });

  if (activeCategory === "all" || debugMode || places.length === 0) {
    return null;
  }

  const color = CATEGORY_META[activeCategory].highlightColor;

  const handleOver = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    hoveredRef.current = true;
    document.body.style.cursor = "pointer";
  };

  const handleOut = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    hoveredRef.current = false;
    document.body.style.cursor = "auto";
  };

  return (
    <group name="CATEGORY_HIGHLIGHTS">
      {places.map((place, idx) => {
        const [cx, cy, cz] = place.center;
        const isOutdoor = place.heightM <= 0;
        const isSelected = place.id === selectedId;
        const outerR = isOutdoor
          ? Math.min(Math.max(place.boundingRadius * 0.72, 16), 62)
          : Math.min(Math.max(place.boundingRadius * 0.85, 13), 44);
        const innerR = outerR * (isOutdoor ? 0.85 : 0.86);
        const stemHeight = Math.max(place.heightM, 6) + 6;
        const topY = cy + stemHeight + 1;
        const ringY = cy + 0.55;
        const scaleBoost = isSelected ? 1.18 : 1.0;

        return (
          <group key={place.id}>
            {/* Glowing ground highlight ring (and translucent fill disc for outdoor venues) */}
            <mesh
              position={[cx, ringY, cz]}
              rotation={[-Math.PI / 2, 0, 0]}
              renderOrder={4}
              onPointerOver={handleOver}
              onPointerOut={handleOut}
              onClick={(e) => {
                if (e.delta > 6) return;
                e.stopPropagation();
                onSelect(place);
              }}
            >
              <ringGeometry args={[innerR, outerR, 48]} />
              <meshBasicMaterial
                ref={(el) => {
                  ringMatRefs.current[idx] = el;
                }}
                color={isSelected ? "#FFFFFF" : color}
                transparent
                opacity={0.86}
                depthWrite={false}
                side={THREE.DoubleSide}
                toneMapped={false}
              />
            </mesh>

            {isOutdoor && (
              <mesh
                position={[cx, ringY - 0.05, cz]}
                rotation={[-Math.PI / 2, 0, 0]}
                renderOrder={3}
                onPointerOver={handleOver}
                onPointerOut={handleOut}
                onClick={(e) => {
                  if (e.delta > 6) return;
                  e.stopPropagation();
                  onSelect(place);
                }}
              >
                <circleGeometry args={[innerR, 48]} />
                <meshBasicMaterial
                  color={color}
                  transparent
                  opacity={isNight ? 0.24 : 0.18}
                  depthWrite={false}
                  side={THREE.DoubleSide}
                  toneMapped={false}
                />
              </mesh>
            )}

            {/* Vertical beacon stem */}
            <mesh
              position={[cx, cy + stemHeight / 2 + 0.4, cz]}
              renderOrder={5}
            >
              <cylinderGeometry args={[0.38, 0.38, stemHeight, 8]} />
              <meshBasicMaterial
                color={color}
                transparent
                opacity={isNight ? 0.72 : 0.58}
                depthWrite={false}
                toneMapped={false}
              />
            </mesh>

            {/* Floating clickable octahedron marker */}
            <mesh
              ref={(el) => {
                beaconRefs.current[idx] = el;
              }}
              position={[cx, topY, cz]}
              scale={scaleBoost}
              renderOrder={6}
              onPointerOver={handleOver}
              onPointerOut={handleOut}
              onClick={(e) => {
                if (e.delta > 6) return;
                e.stopPropagation();
                onSelect(place);
              }}
            >
              <octahedronGeometry args={[3.4, 0]} />
              <meshBasicMaterial
                color={isSelected ? "#FFFFFF" : color}
                transparent
                opacity={0.95}
                toneMapped={false}
              />
            </mesh>
          </group>
        );
      })}
    </group>
  );
}
