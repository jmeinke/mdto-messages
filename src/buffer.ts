import { convert } from "./render.js";
import { ConversionError, type Target } from "./api.js";

/** Collect UTF-8 chunks and parse the complete draft once, on finish. */
export class DraftBuffer {
  private readonly chunks: Uint8Array[] = [];
  private size = 0;
  private closed = false;

  append(chunk: Uint8Array): void {
    if (this.closed || !(chunk instanceof Uint8Array))
      throw new ConversionError("INVALID_INPUT");
    if (this.size + chunk.byteLength > 131072)
      throw new ConversionError("LIMIT");
    if (chunk.byteLength) this.chunks.push(chunk.slice());
    this.size += chunk.byteLength;
  }

  finish(destination: Target, options?: Parameters<typeof convert>[2]) {
    if (this.closed) throw new ConversionError("INVALID_INPUT");
    this.closed = true;
    const data = new Uint8Array(this.size);
    let offset = 0;
    for (const chunk of this.chunks) {
      data.set(chunk, offset);
      offset += chunk.length;
    }
    this.chunks.length = 0;
    let text: string;
    try {
      text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(
        data,
      );
    } catch {
      throw new ConversionError("INVALID_INPUT");
    }
    return convert(text, destination, options);
  }
}
