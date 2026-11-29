const absoluteLink = new RegExp(
  "^(?:https?://[A-Za-z0-9-]+(?:\\.[A-Za-z0-9-]+)*(?::[0-9]{1,5})?(?:[/?#][^\\s]*)?|mailto:[A-Za-z0-9.!#$%&'*+=?^_{}~-]+@[A-Za-z0-9-]+(?:\\.[A-Za-z0-9-]+)*(?:\\?[^\\s]*)?)$",
  "i",
);
// Normalize only the hostname. URL serialization of the full destination would
// alter authored path escapes, casing, query parameters and default ports.
export function normalizeLink(url: string): string | undefined {
  if (
    /[\\<>"\s\u0000-\u001f\u007f-\u009f]/u.test(url) ||
    /%(?![a-f0-9]{2})/i.test(url)
  )
    return undefined;
  const webHost = /^(https?:\/\/)([^/:?#]+)(.*)$/i.exec(url);
  if (webHost && /[^\x00-\x7f]/.test(webHost[2])) {
    if (!/^[\p{L}\p{N}\p{M}.\-]+$/u.test(webHost[2])) return undefined;
    if (
      webHost[2]
        .split(".")
        .some((label) => label.startsWith("-") || label.endsWith("-"))
    )
      return undefined;
    try {
      // The suffix keeps numeric labels out of the URL parser's IPv4 rules.
      const suffix = ".example";
      const ascii = new URL("http://" + webHost[2] + suffix).hostname.slice(
        0,
        -suffix.length,
      );
      if (
        ascii.length > 253 ||
        ascii
          .split(".")
          .some(
            (label) =>
              !label.length ||
              label.length > 63 ||
              label.startsWith("-") ||
              label.endsWith("-"),
          )
      )
        return undefined;
      url = webHost[1] + ascii + webHost[3];
    } catch {
      return undefined;
    }
  }
  return absoluteLink.test(url) ? url : undefined;
}

/** Preserve an authored Latin hostname for readers, after the destination
 * has passed IDNA and URL validation. Other scripts use the ASCII URL. */
export function displayLink(authored: string, destination: string): string {
  const match = /^(https?:\/\/)([^/:?#]+)(.*)$/i.exec(authored);
  if (!match || !/[^\x00-\x7f]/.test(match[2])) return destination;
  const host = match[2].normalize("NFC");
  for (const c of host) {
    if (/^[A-Za-z0-9.-]$/.test(c)) continue;
    if (!/^[\u00c0-\u024f\u1e00-\u1eff]$/u.test(c) || !/^\p{L}$/u.test(c))
      return destination;
  }
  return match[1] + host + match[3];
}
