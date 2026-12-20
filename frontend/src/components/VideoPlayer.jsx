import { mediaUrl } from "../services/api.js";

// The browser asks for byte ranges as the viewer seeks; the server fetches only those chunks.
export default function VideoPlayer({ file, audio = false }) {
  const Tag = audio ? "audio" : "video";
  return <Tag className="player" controls autoPlay preload="metadata" src={mediaUrl(file.id, "stream")} />;
}
