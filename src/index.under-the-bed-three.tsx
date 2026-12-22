import { Composition, registerRoot } from "remotion";
import { Film, FRAMES, Picture } from "./videos/under-the-bed-three/Film";
import { FPS } from "./videos/under-the-bed-three/parts";

const s = { durationInFrames: FRAMES, fps: FPS, width: 1080, height: 1920 };
registerRoot(() => <><Composition id="under-the-bed-three" component={Film} {...s} /><Composition id="utb3-picture" component={Picture} {...s} /></>);
