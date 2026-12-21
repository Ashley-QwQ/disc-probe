// One set of scene durations for the page-sized moves (DESIGN.md Motion: scenes 300–650 ms; the paper bag's
// slow motion is its own and stays out of this). index.html mirrors them as --scene-in / --scene-out.
// SCENE_IN: from the click to a scene settled; SCENE_OUT: leaving it again (a little quicker, as the way back
// is already known); SCENE_LEAD: how long a page waits for the lobby push to get under way before it follows,
// counted inside SCENE_IN.
export const SCENE_IN = 600, SCENE_OUT = 520, SCENE_LEAD = 80;
