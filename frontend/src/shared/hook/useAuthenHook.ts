import { useContext } from 'react'
import { AuthContext } from '@/shared/context/AuthContext'

const useAuthenHook = () => {
  const authContext = useContext(AuthContext)
  if (!authContext) throw new Error('useAuthenHook phải nằm bên trong AuthProvider')
  return authContext
}
export default useAuthenHook
