import { retrieveLaunchParams } from '@telegram-apps/sdk-react'
import { useMe } from '../../api/me'

function photoUrl(): string | undefined {
  try {
    return retrieveLaunchParams().tgWebAppData?.user?.photo_url
  } catch {
    return undefined // not inside Telegram
  }
}

export function Header() {
  const name = useMe().data?.first_name ?? ''
  const photo = photoUrl()
  return (
    <header className="profile__head">
      {photo ? (
        <img className="profile__avatar" src={photo} alt="" />
      ) : (
        <span className="profile__avatar" aria-hidden="true">
          {name.slice(0, 1).toUpperCase()}
        </span>
      )}
      <h1>{name}</h1>
    </header>
  )
}
