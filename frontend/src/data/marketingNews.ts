/**
 * 数字营销 - 行业洞察与新闻动态（本来生活公众号文章）
 * 按发表日期倒序维护；新增文章在数组顶部插入即可，无需改页面。
 * 日期格式统一 YYYY-MM-DD。
 */
export interface MarketingNews {
  title: string
  date: string
  url: string
  /** 栏目标签（可选），如 环球对话 / 市场观察 / 邀请函 */
  tag?: string
}

export const marketingNews: MarketingNews[] = [
  { title: '从日常消费到企业礼赠：2026生鲜食品礼业趋势论坛在深圳举办', date: '2026-10-22', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655436869&idx=1&sn=702c0abca4ab97dce6bc836ade0f677a&chksm=80159699b7621f8f76ffdc4bed1b9e47370c87efe6d6a17617ca1c9a07ea71737b2ea7d70743#rd' },
  { title: '邀请函 | 10月20日，生鲜食品礼业趋势论坛登陆深圳礼品展', date: '2026-10-15', tag: '邀请函', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655436825&idx=1&sn=25de7a7c43be840504431bbccf24ef94&chksm=801596c5b7621fd303ddc1d2975470aaa8a92f24fe2c01758e1891046fda938335bf4b437944#rd' },
  { title: '高温季福利观察：人均100元，怎样把“清凉”送到位？', date: '2026-07-31', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655436564&idx=1&sn=b83d431f337e34cc2351101bf9b1f072&chksm=8015e9c8b76260deeba21cc993405def4601f57625831b31ec951a08c27af31f0d2c07246f52#rd' },
  { title: '企业消费微趋势：营销礼赠需求正在升温', date: '2026-07-22', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655436500&idx=1&sn=9b0fb00c66f4a04ee2d7e26fa4528c5c&chksm=8015e808b762611e34b67f261bae0f686c48a6b731c9b809ae9b4d9866a0095438cd15c4d1e5#rd' },
  { title: '从枝头到餐桌，一颗水果如何留住新鲜？', date: '2026-07-08', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655436465&idx=1&sn=d5ac9b254d9bbfc7b149f9923a91db1b&chksm=8015e86db762617bff2c2942596ba8f9ff121395fd996dd669dc4f1d72b3fbe4cd669da1b7ea#rd' },
  { title: '不只是“发粽子”，端午企业采购正在发生这些变化', date: '2026-07-06', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655436390&idx=1&sn=4c5b10f7c6ffa5c292365928420fece3&chksm=8015e8bab76261aca11a520e716e9b91933cc6d702596457444debdf1cf93d30775e79390091#rd' },
  { title: '荔枝减产、榴莲价格不降反稳，今夏水果市场有哪些新变化？', date: '2026-06-17', tag: '市场观察', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655436146&idx=1&sn=739da9176cbfcc137b6a6f4006a417b9&chksm=8015ebaeb76262b85ab3e1a7497bbc1ce94e4225a4fd887e986cb084ca325c54c56ed0ee8c64#rd' },
  { title: '不只是“送清凉”，高温季企业采购正在发生这些变化', date: '2026-06-15', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655436129&idx=1&sn=91bd80d321d784479eb000285d185a17&chksm=8015ebbdb76262ab983037ea14944a660e3f2f311863324417dc3c350e0623c3e8af5c916dc9#rd' },
  { title: '食品福利更重要了，只是因为经济下行吗？', date: '2026-05-29', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655435873&idx=1&sn=1dc921ecf8596526148d69313bd2bab3&chksm=8015eabdb76263ab161f1de9f65cfa1107fd71023e32eb257bea9d7f625949c70af5a059e492#rd' },
  { title: '将中国视为“全球增长核心”，佳沛继续加码', date: '2026-05-12', tag: '环球对话', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655435717&idx=1&sn=33d7786b15027582662ef0762020138a&chksm=8015ed19b762640f1b3061f65faaaf5ab12976cb2524a9f6a1ed9c549fab5df5a33e762841ef#rd' },
  { title: '选对方案，比增加预算更重要', date: '2026-05-07', tag: '企业福利采购', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655435615&idx=1&sn=6cd29b1c73c058f9adf52742a88c2574&chksm=8015ed83b7626495916925bb64bc0873a6771b5571d596684f131bed67eb7177f0c7ad367b82#rd' },
  { title: '从“发福利”到“做配置”：2026马年春节企业消费正在发生什么', date: '2026-02-10', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655434903&idx=1&sn=67a517c9c5ec2276c7d528dcb72695bf&chksm=8015ee4bb762675de7d1deb76d918c86fc9f74a882c02e657ef5ee46358e5d9e70daca2e6818#rd' },
  { title: '过去一年本来生活做了这些事（下）', date: '2026-02-05', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655434784&idx=1&sn=05973a32d18673b94076c3c43670ff5c&chksm=8015eefcb76267ea0cf51f237a91d68006f1408e73a613ddddf7ab8a050743643057dd994311#rd' },
  { title: '过去一年本来生活做了这些事（上）', date: '2026-02-04', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655434687&idx=1&sn=10359622961878a9cd757a17f8681207&chksm=8015e163b76268753410192e1e35086d96f4900f58fbed518d896441dba1786868916f85956d#rd' },
  { title: '2026年，企业员工福利与营销礼品如何选更“值”？', date: '2026-01-28', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655434590&idx=1&sn=4698bc510884571a21523f3451fc9524&chksm=8015e182b762689414a851d4f5fc6750468e2fbaec6c08d9ed38ca845b711e0d2af9e9b23242#rd' },
  { title: '对话本来生活买手：为国货与消费找“最优解”', date: '2025-11-26', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655434025&idx=1&sn=63845e2a7f6c3457633895af4dd3401c&chksm=8015e3f5b7626ae38c0a96d4f766ad7a2de0e2c8ad34c506446bf8255462a62b7932ec27f535#rd' },
  { title: '2025年中秋企业消费新风向：健康、体验与文化审美三重升级', date: '2025-10-10', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655432953&idx=1&sn=c310347d95d4e843addc145dddcd1216&chksm=8015e625b7626f33402da3bfeb0d8504dc7deae1cfe1d7afd9dd0cb9e368e8163ecac928f2a3#rd' },
  { title: '企业支持农业，何以，何为？', date: '2025-07-02', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655430960&idx=1&sn=72f1f20395c7b1fd7fc495a6c904e7d7&chksm=8015ffecb76276faa250afeb34fa602c3f3c580380a7cb22fb775e366b906d1a3d2fc3017555#rd' },
  { title: '2025端午企业消费业绩增长超10%，呈现四大核心趋势', date: '2025-05-29', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655429683&idx=1&sn=aecfb47c560db333be6805f307a46f04&chksm=8015f2efb7627bf953e268322f9d3a36cb2ac7e57f9092dfc733741de2f120c61905326d29f5#rd' },
  { title: '对标车厘子，国产大樱桃系统升级中', date: '2025-05-26', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655429662&idx=1&sn=e4bcb4283a5a46fb826fc81ef885ab88&chksm=8015f2c2b7627bd45a61c298e738077111d4758ce128be08c42b0357fefebfe4283cc034f695#rd' },
  { title: '本来生活洞察：2025企业员工福利新“食”力趋势', date: '2025-05-07', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655429125&idx=1&sn=ed90168911e74ded2c0c7a15dac92b77&chksm=8015f4d9b7627dcf49f3d04c35a6de4642ad794ba907bfa5f8063fbbfb3fa0bd796a0dd7070d#rd' },
  { title: '一年在中国卖出14亿颗奇异果，佳沛如何赢得消费者青睐？', date: '2025-04-14', tag: '环球对话', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655428547&idx=1&sn=b26c93ec5e667534a7bc30e9e6edcda1&chksm=8015c91fb7624009c032b6a21676a8378ee33e93d115df55c6f2dadb13882d86efcfe17be75a#rd' },
  { title: '本来生活助力能源行业消费帮扶合作行动五年回顾', date: '2025-01-22', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655423280&idx=1&sn=cdc062559d77a2326e32b987e69ea527&chksm=8015ddecb76254faa71862312baae18c8c5c3ac399dd6c7cbfbeb67888061647884bfe549376#rd' },
  { title: '2025年货季企业食品消费：质价比需求加速行业汰换，多元化特色全方位显现', date: '2025-01-21', url: 'http://mp.weixin.qq.com/s?__biz=MzAxMzA4MzU3MQ==&mid=2655423223&idx=1&sn=8c6fc7f56d96e5c885363a374115a3ff&chksm=8015dc2bb762553d6f443d12809f0c98ecc94f698172c3ffacc0f51309bc0f0d300fc9d57431#rd' }
]

/** 按年份分组（倒序） */
export const newsByYear = marketingNews.reduce<Record<string, MarketingNews[]>>((acc, item) => {
  const y = item.date.slice(0, 4)
  ;(acc[y] ||= []).push(item)
  return acc
}, {})
