import { expect, test, type Locator } from '@playwright/test'

const atlas = new URL('../../docs/text-atlas/index.html', import.meta.url).href

// Use the visible disclosure controls just as a reader would, from outside in.
async function reveal(target: Locator) {
  const closed = target.locator('xpath=ancestor::details[not(@open)]')
  while (await closed.count()) {
    await closed.first().locator(':scope > summary').click()
  }
  await expect(target).toBeVisible()
}

function geometry(svg: Locator) {
  return svg
    .locator('path, line, polyline, polygon, rect, circle, ellipse')
    .evaluateAll((marks) =>
      marks.map((mark) => (mark.cloneNode(false) as Element).outerHTML).join(''),
    )
}

test('the offline dashboard tells each pair’s story before offering detailed analysis', async ({
  page,
}) => {
  await page.goto(atlas)
  const documentStart = await page.evaluate(() => performance.timeOrigin)
  const expanded = page.locator('#more-analysis')
  const selected = page.locator('.pair-link[aria-pressed="true"]')

  for (const item of [
    {
      pair: 'sql',
      words: [301, 558],
      paragraphs: [3, 17],
      loopCounts: [
        [0, 1],
        [0, 1],
        [2, 2],
      ],
      language: /9\.97.*3\.76/,
      scale: /14\.6%.*13\.6%/,
    },
    {
      pair: 'science',
      words: [936, 1012],
      paragraphs: [11, 11],
      loopCounts: [
        [0, 0],
        [1, 0],
        [2, 2],
      ],
      language: /4 of the rewrite’s 6/,
      scale: /31\.4%.*68\.4%/,
    },
  ]) {
    if (item.pair === 'science') await page.locator('.pair-link[data-pair="science"]').click()
    await expect(selected).toHaveAttribute('data-pair', item.pair)
    await expect(page.locator('#study-title')).toBeVisible()
    await expect(page.locator('#lead')).toHaveText(/\S/)
    await expect(expanded).toHaveJSProperty('open', false)
    expect(await page.evaluate(() => performance.timeOrigin)).toBe(documentStart)

    const projection = page.locator('#vector-method')
    const vectors = page.locator('#vector-display svg')
    const loops = page.locator('#tda-display svg')
    for (const chart of [vectors, loops, page.locator('#weave svg')]) {
      await expect(chart.first()).toBeVisible()
    }
    for (const id of ['vector-caption', 'tda-caption', 'group-finding']) {
      await expect(page.locator('#' + id)).toBeVisible()
      await expect(page.locator('#' + id)).toHaveText(/\S/)
    }
    await expect(page.locator('#weave path')).toHaveCount(item.paragraphs[1])
    const drawings = new Set<string>()
    for (const method of ['umap', 'tsne', 'pca']) {
      await projection.selectOption(method)
      await expect(vectors).toHaveCount(2)
      for (const route of await vectors.all()) {
        await expect(route).toHaveAccessibleName(/eight sections in reading order/)
        await expect(route.locator('line')).toHaveCount(7)
      }
      drawings.add(await geometry(vectors))
    }
    expect(drawings.size).toBe(3)
    const barcodes = new Set<string>()
    for (const [index, count] of ['4', '8', '12'].entries()) {
      await page.locator('#tda-count').selectOption(count)
      for (const [version, expected] of item.loopCounts[index].entries()) {
        await expect(loops.nth(version).locator('g line')).toHaveCount(expected)
      }
      barcodes.add(await geometry(loops))
    }
    expect(barcodes.size).toBe(3)
    await expect(page.locator('#language-finding')).toBeHidden()
    await expect(page.locator('#scale-finding')).toBeHidden()
    await expect(page.locator('#rhythm-plot')).toBeHidden()
    for (const format of ['svg', 'png']) {
      await expect(page.locator('#save-' + format)).toHaveAttribute(
        'href',
        'figures/' + item.pair + '-shape.' + format,
      )
    }
    await reveal(page.locator('#language-finding'))
    await expect(page.locator('#language-finding')).toHaveText(item.language)
    await expect(page.locator('#scale-finding')).toHaveText(item.scale)
    await reveal(page.locator('#rhythm-plot svg').first())
    await expect(page.locator('#rhythm-reading')).toHaveText(/\S/)
    const bands = page.getByRole('tab', { name: 'Reading bands', includeHidden: true })
    await reveal(bands)
    await bands.click()
    await expect(page.locator('.band-original .band-strip')).toHaveCount(10)
    await expect(page.locator('.band-rewrite .band-strip')).toHaveCount(10)
    await page.locator('.band-original [data-feature="commas"]').click()
    await expect(page.locator('.band-rewrite [data-feature="commas"]')).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await page.locator('#band-resolution').selectOption('8')
    await expect(page.locator('.energy-row')).toHaveCount(3)
    await page.getByRole('tab', { name: 'Recurrence' }).click()
    for (const [index, version] of ['original', 'rewrite'].entries()) {
      await expect(page.locator('.v-' + version + ' figcaption')).toContainText(
        item.words[index].toLocaleString('en-US') + ' words',
      )
      await expect(page.locator('.architecture-card.' + version + ' rect')).toHaveCount(
        item.paragraphs[index],
      )
    }
    await page.locator('#blocks').selectOption('4')
    await expect(page.locator('.plot-panel g rect')).toHaveCount(32)
    const figure = page
      .locator('a[download][href="figures/' + item.pair + '-advanced.svg"]')
      .first()
    await expect(figure).toBeAttached()
  }
  await page.goBack()
  await expect(selected).toHaveAttribute('data-pair', 'sql')
  await expect(page.locator('#weave path')).toHaveCount(17)
  expect(await page.evaluate(() => performance.timeOrigin)).toBe(documentStart)
})

test('paragraph matches, rates, and loop results stay within the current document pair', async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 800 })
  await page.goto(atlas)
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
  const paragraph = page.locator('#selected-para')
  await reveal(paragraph)
  await paragraph.selectOption('7')
  await reveal(page.locator('#left-text'))
  await expect(page.locator('#selected-label')).toHaveText('Original 2 → rewrite 7')
  await expect(page.locator('#left-text')).toContainText('NoSQL databases encompass')
  await expect(page.locator('#right-text')).toContainText('Conceptually these databases')
  await reveal(page.locator('#alignment'))
  await page.locator('#alignment').selectOption('free')
  await expect(page.locator('#selected-label')).toHaveText('Original 1 → rewrite 7')
  await expect(page.locator('#left-text')).toContainText('SQL databases generally refer')
  const rates = page.locator('.rate-line b')
  await reveal(rates.first())
  await expect(rates).toHaveText(['−6.20', '−6.07', '−0.13'])
  await page.locator('#feature').selectOption('questions')
  await expect(rates.first()).toHaveText('+0.54')
  await reveal(page.locator('#top-count'))
  await page.locator('#top-count').selectOption('4')
  await expect(page.locator('#barcodes .bars span')).toHaveCount(0)
  await page.locator('#top-space').selectOption('meaning')
  await expect(page.locator('#barcodes .bars').last().locator('span')).toHaveCount(1)

  await page.locator('.pair-link[data-pair="science"]').click()
  await reveal(page.locator('#left-text'))
  await expect(page.locator('#left-text')).toContainText('study might show')
  await expect(page.locator('#right-text')).toContainText(
    'Suppose a city puts up surveillance cameras',
  )
  await reveal(page.locator('#alignment'))
  await page.locator('#alignment').selectOption('identity')
  await expect(page.locator('#selected-label')).toHaveText('Original 1 → rewrite 1')
  await expect(page.locator('#left-text')).toContainText('Secularism and scientific methods')
  await reveal(rates.first())
  await page.locator('#feature').selectOption('commas')
  await expect(rates).toHaveText(['−2.01', '−1.88', '−0.13'])
  await reveal(page.locator('#top-space'))
  await page.locator('#top-space').selectOption('meaning')
  await expect(page.locator('#barcodes .bars').first().locator('span')).toHaveCount(1)
  await expect(page.locator('#barcodes .bars').last().locator('span')).toHaveCount(0)
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
})

test('bookmarked atlas pages resolve to the associated pair and expand the referenced analysis', async ({
  page,
}) => {
  await page.goto(new URL('order.html?pair=science', atlas).href)
  await expect(page).toHaveURL(new URL('index.html?pair=science', atlas).href)
  await expect(page.locator('.pair-link[aria-pressed="true"]')).toHaveAttribute(
    'data-pair',
    'science',
  )
  await expect(page.locator('#weave path')).toHaveCount(11)

  await page.goto(new URL('methods.html?pair=sql#alignment', atlas).href)
  await expect(page).toHaveURL(new URL('index.html?pair=sql#paragraph-matches', atlas).href)
  await expect(page.locator('.pair-link[aria-pressed="true"]')).toHaveAttribute('data-pair', 'sql')
  await expect(page.locator('#alignment-mode')).toBeVisible()
  await expect(page.locator('#heatmap .heat-cell')).toHaveCount(3 * 17)
  await expect(page.locator('#more-analysis')).toHaveJSProperty('open', true)
})
