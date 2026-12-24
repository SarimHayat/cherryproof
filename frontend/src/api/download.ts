import { requestFile } from "./client";

/** Fetch a protected file and hand it to the browser to save. */
export async function download(path: string, name: string) {
  const file = await requestFile(path);
  // The server never sends an empty file. Download managers such as IDM take over the request
  // and hand the page an empty answer, which would otherwise be saved as a broken file.
  if (file.size === 0) {
    throw new Error("A download manager on this computer took over this download. Look for the file there.");
  }
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  // Give the browser time to start the download before the address stops working.
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
