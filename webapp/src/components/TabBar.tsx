import { NavLink } from 'react-router-dom'
import { BookOpen, CalendarCheck, HandHeart, Home, MessageCircleHeart, User, type LucideIcon } from 'lucide-react'
import { useT } from '../i18n/useT'

const TABS: { to: string; key: string; Icon: LucideIcon }[] = [
  { to: '/', key: 'app.tabs.home', Icon: Home },
  { to: '/bible', key: 'app.tabs.bible', Icon: BookOpen },
  { to: '/plans', key: 'app.tabs.plans', Icon: CalendarCheck },
  { to: '/prayers', key: 'app.tabs.prayers', Icon: HandHeart },
  { to: '/pastor', key: 'app.tabs.pastor', Icon: MessageCircleHeart },
  { to: '/profile', key: 'app.tabs.profile', Icon: User },
]

export function TabBar() {
  const t = useT()
  return (
    <nav className="tabbar">
      {TABS.map(({ to, key, Icon }) => (
        <NavLink key={to} to={to} end={to === '/'} className="tabbar__item">
          <Icon size={22} aria-hidden="true" />
          <span>{t(key)}</span>
        </NavLink>
      ))}
    </nav>
  )
}
