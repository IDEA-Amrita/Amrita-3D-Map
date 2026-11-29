"use client";

import { useEffect, useMemo } from "react";
import * as THREE from "three";

interface TennisFloodlightsProps {
  nightFactor: number;
}

// Positions in glTF/world space (x, y up, z), matching `pipeline/heroes/tennis_courts.py`:
// court top Z_TOP = -4.33, lamp heads on 10 m poles, enclosure rotated 4.2 deg.
// If the courts are moved in the pipeline, update these from its POLES_UV / COURT_CENTERS_U.
const ROT_Y = (4.2 * Math.PI) / 180;
const COURT_Y = -4.33;
const ENCLOSURE_CENTER: [number, number] = [124.4, 349.3];
const LAMP_HEADS: Array<[number, number, number]> = [
  [108.25, 5.67, 359.51],
  [107.6, 5.67, 350.53],
  [106.94, 5.67, 341.56],
  [141.86, 5.67, 357.04],
  [141.2, 5.67, 348.07],
  [140.55, 5.67, 339.09],
  [124.88, 5.67, 355.78],
  [123.92, 5.67, 342.82],
];
const COURT_CENTERS: Array<[number, number]> = [
  [116.42, 349.89],
  [132.38, 348.71],
];

const LED_WHITE = "#F2F7FF";

function makeRadialTexture(stops: Array<[number, string]>): THREE.CanvasTexture {
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    for (const [at, color] of stops) {
      g.addColorStop(at, color);
    }
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Night lighting for the tennis courts: glowing LED heads with halos on the eight floodlight poles,
 * soft cool-white pools of light on both courts, and one point light so the fence and trees nearby pick
 * up the spill. Everything stays mounted with zero intensity by day so the scene's shaders don't recompile
 * when the time of day changes.
 */
export default function TennisFloodlights({ nightFactor }: TennisFloodlightsProps) {
  const textures = useMemo(
    () => ({
      halo: makeRadialTexture([
        [0, "rgba(255,255,255,1)"],
        [0.18, "rgba(240,247,255,0.85)"],
        [0.5, "rgba(210,228,255,0.22)"],
        [1, "rgba(200,220,255,0)"],
      ]),
      pool: makeRadialTexture([
        [0, "rgba(255,255,255,0.95)"],
        [0.55, "rgba(245,250,255,0.75)"],
        [0.85, "rgba(235,244,255,0.25)"],
        [1, "rgba(230,240,255,0)"],
      ]),
    }),
    [],
  );

  useEffect(() => {
    return () => {
      textures.halo.dispose();
      textures.pool.dispose();
    };
  }, [textures]);

  const lit = nightFactor > 0.02;
  const f = lit ? nightFactor : 0;

  return (
    <group name="NIGHT_TENNIS_FLOODLIGHTS">
      <pointLight
        position={[ENCLOSURE_CENTER[0], COURT_Y + 9, ENCLOSURE_CENTER[1]]}
        color={LED_WHITE}
        intensity={260 * f}
        distance={70}
        decay={2}
      />
      {lit && (
        <>
          {LAMP_HEADS.map(([x, y, z], i) => (
            <group key={i} position={[x, y, z]} rotation={[0, ROT_Y, 0]}>
              <mesh>
                <boxGeometry args={[0.7, 0.22, 0.5]} />
                <meshStandardMaterial color={LED_WHITE} emissive={LED_WHITE} emissiveIntensity={3 * f} toneMapped={false} />
              </mesh>
              <sprite scale={[4.5, 4.5, 1]}>
                <spriteMaterial
                  map={textures.halo}
                  color={LED_WHITE}
                  transparent
                  opacity={0.9 * f}
                  depthWrite={false}
                  blending={THREE.AdditiveBlending}
                  toneMapped={false}
                />
              </sprite>
            </group>
          ))}
          {/* Whole enclosure: the photos show the green surround lit as brightly as the courts */}
          <mesh
            position={[ENCLOSURE_CENTER[0], COURT_Y + 0.13, ENCLOSURE_CENTER[1]]}
            rotation={[-Math.PI / 2, 0, ROT_Y]}
            renderOrder={2}
          >
            <planeGeometry args={[46, 46]} />
            <meshBasicMaterial
              map={textures.pool}
              color={LED_WHITE}
              transparent
              opacity={0.3 * f}
              depthWrite={false}
              blending={THREE.AdditiveBlending}
              toneMapped={false}
            />
          </mesh>
          {COURT_CENTERS.map(([x, z], i) => (
            <mesh
              key={i}
              position={[x, COURT_Y + 0.14, z]}
              rotation={[-Math.PI / 2, 0, ROT_Y]}
              renderOrder={2}
            >
              <planeGeometry args={[15, 30]} />
              <meshBasicMaterial
                map={textures.pool}
                color={LED_WHITE}
                transparent
                opacity={0.32 * f}
                depthWrite={false}
                blending={THREE.AdditiveBlending}
                toneMapped={false}
              />
            </mesh>
          ))}
        </>
      )}
    </group>
  );
}
