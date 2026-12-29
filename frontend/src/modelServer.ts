export interface Destination {
  host: string
  here: boolean // this computer
  encrypted: boolean
}

const THIS_COMPUTER = ['localhost', '127.0.0.1', '[::1]'] // the same as LOOPBACK_HOSTS on the server

/** Where an address leads, to ask about it before it is saved. Null if it is not a whole address. */
export function destination(address: string): Destination | null {
  try {
    const url = new URL(address.trim())
    if (!url.hostname) return null
    return { host: url.hostname, here: THIS_COMPUTER.includes(url.hostname), encrypted: url.protocol === 'https:' }
  } catch {
    return null
  }
}
