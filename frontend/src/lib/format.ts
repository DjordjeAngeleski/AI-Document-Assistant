export function formatFileSize(bytes: number): string {
  const mib = bytes / (1024 * 1024)

  return mib >= 1
    ? `${mib.toFixed(1)} MB`
    : `${Math.ceil(bytes / 1024)} KB`
}
