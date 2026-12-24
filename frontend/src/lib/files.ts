const MAX_FILE_BYTES = 5 * 1024 * 1024

/** Check the size before uploading. The API checks it again, with the file's real type. */
export const fileProblem = (file: File): string | undefined =>
  file.size > MAX_FILE_BYTES ? 'The file must be 5 MB or smaller' : undefined
