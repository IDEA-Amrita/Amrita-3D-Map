/**
 * Stops surfaces that share a plane from speckling ("z-fighting").
 *
 * The campus model has many faces built back to back with no thickness between them (a parapet's outer and inner
 * face, a roof slab and the ceiling under it). Both sides are drawn, so the two tie on depth and each pixel picks
 * one at random. Counting a back face as 1 cm farther lets the face turned towards the camera always win, while
 * single-sheet details (leaves, railings) still show from both sides.
 *
 * Materials with a `DEPTH_LIFT` define (window glass) are also counted 8 mm nearer, so glass wins a tie with the
 * frame panel behind it.
 */
import * as THREE from "three";

const PLAIN = "log2( vFragDepth )";
const chunk = THREE.ShaderChunk.logdepthbuf_fragment;

if (chunk.includes(PLAIN)) {
  THREE.ShaderChunk.logdepthbuf_fragment = chunk.replace(
    PLAIN,
    `log2( vFragDepth + ( gl_FrontFacing ? 0.0 : 0.01 )
    #ifdef DEPTH_LIFT
      - 0.008
    #endif
    )`,
  );
} else if (!chunk.includes("gl_FrontFacing")) {
  console.warn("depthTieBreak: three.js depth shader changed; coplanar surfaces may flicker");
}
