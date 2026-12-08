import { router } from './router'

it('mọi trang có trang lỗi riêng; trang trong khung chính lỗi thì vẫn giữ thanh bên và đầu trang', () => {
  expect(router).toHaveLength(1)
  expect(router[0].errorElement).toBeTruthy()
  const main = router[0].children!.find((route) => route.path === '/')!
  expect(main.children).toHaveLength(1)
  expect(main.children![0].errorElement).toBeTruthy()
  expect(main.children![0].children!.some((route) => route.path === 'assistant')).toBe(true)
})
