export const framePhotoPaths = Array.from({ length: 10 }, (_, index) => (
  `/assets/frame-photos/frame-${String(index + 1).padStart(2, "0")}.jpg`
));
