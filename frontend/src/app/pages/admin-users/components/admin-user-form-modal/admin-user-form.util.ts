import type { AdminUser } from '@/shared/types/admin-user.type'
import type { AdminUserFormValues } from './admin-user-form.type'

const PASSWORD_LOWER = 'abcdefghijkmnopqrstuvwxyz'
const PASSWORD_UPPER = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
const PASSWORD_DIGITS = '23456789'
const PASSWORD_SYMBOLS = '@#$%&*!'
const PASSWORD_ALL = PASSWORD_LOWER + PASSWORD_UPPER + PASSWORD_DIGITS + PASSWORD_SYMBOLS

const randomChar = (source: string) => source[crypto.getRandomValues(new Uint32Array(1))[0] % source.length]

// Sinh mật khẩu 12 ký tự, đảm bảo có đủ chữ thường, chữ hoa, số và ký tự đặc biệt
const generatePassword = () => {
  const characters = [
    randomChar(PASSWORD_LOWER),
    randomChar(PASSWORD_UPPER),
    randomChar(PASSWORD_DIGITS),
    randomChar(PASSWORD_SYMBOLS)
  ]
  while (characters.length < 12) characters.push(randomChar(PASSWORD_ALL))

  for (let index = characters.length - 1; index > 0; index -= 1) {
    const swapIndex = crypto.getRandomValues(new Uint32Array(1))[0] % (index + 1)
    const current = characters[index]
    characters[index] = characters[swapIndex]
    characters[swapIndex] = current
  }

  return characters.join('')
}

const buildDefaultValues = (user: AdminUser | null): AdminUserFormValues => {
  if (!user) {
    return {
      fullname: '',
      username: '',
      password: generatePassword(),
      email: '',
      phone: '',
      roles: [],
      employeeId: null,
      unlinkEmployee: false
    }
  }

  return {
    fullname: user.fullName,
    username: user.username,
    password: '',
    email: user.email,
    phone: user.phone ?? '',
    roles: user.roles,
    employeeId: null,
    unlinkEmployee: false
  }
}

export { generatePassword, buildDefaultValues }
