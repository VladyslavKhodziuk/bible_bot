// Same shape as the bot's build_share_url: %20 for spaces, a literal + stays encoded.
export const shareUrl = (text: string, link: string) =>
  `https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(text)}`
