import { Injectable, ConflictException, NotFoundException   } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';
import { Page, pageQuery } from '../pagination';

@Injectable()
export class WineService {
  private prisma = new PrismaClient();

  async create(data: { name: string, points: number, price?: number | string | null, variety: string, province_name: string, country_name: string, taster_name?: string | null, winery_name: string }): Promise<any> {
    const { name, points, price, variety, province_name, country_name, taster_name, winery_name } = data;

    // Province names are only unique within a country
    const province = await this.prisma.province.findFirst({
      where: { name: province_name, country: { name: country_name } },
    });

    if (!province) {
      throw new NotFoundException(`Province ${province_name} in ${country_name} not found`);
    }

    // Some reviews have no taster
    let taster = null;
    if (taster_name) {
      taster = await this.prisma.taster.findFirst({
        where: { name: taster_name },
      });

      if (!taster) {
        throw new NotFoundException(`Taster with name ${taster_name} not found`);
      }
    }

    const winery = await this.prisma.winery.findFirst({
      where: { name: winery_name },
    });

    if (!winery) {
      throw new NotFoundException(`Winery with name ${winery_name} not found`);
    }

    // The importer names each wine by its title, which is unique, so a resent message finds
    // the wine it already created
    return this.prisma.wine.upsert({
      where: { name },
      update: {},
      create: {
        name,
        points,
        // Some reviews have no price
        price: price == null || price === '' ? null : Number(price),
        variety,
        province: { connect: { id: province.id } },
        ...(taster && { taster: { connect: { id: taster.id } } }),
        winery: { connect: { id: winery.id } },
      },
    });
  }
  

  async getById(id: string): Promise<any | null> {
    const wine = await this.prisma.wine.findUnique({
      where: { id },
    });

    if (!wine) {
      throw new NotFoundException(`Wine with id ${id} not found`);
    }

    return wine;
  }

  async findAll(page?: string, size?: string): Promise<Page<any>> {
    const q = pageQuery(page, size);
    const [items, total] = await this.prisma.$transaction([
      // Sorted, so every page is the same each time it's asked for
      this.prisma.wine.findMany({ skip: q.skip, take: q.take, orderBy: [{ name: 'asc' }, { id: 'asc' }] }),
      this.prisma.wine.count(),
    ]);
    return { items, total, page: q.page, size: q.size };
  }
  
  async update(id: string, data: { name?: string, points?: number, price?: string, variety?: string }): Promise<any> {
    const existingWine = await this.prisma.wine.findUnique({
      where: { id },
    });
  
    if (!existingWine) {
      throw new NotFoundException(`Wine with id ${id} not found`);
    }
  
    // Convert price to number or leave it as is if undefined
    const updatedData: { name?: string, points?: number, price?: number, variety?: string } = {
      name: data.name,
      points: data.points,
      price: data.price ? parseFloat(data.price) : undefined,
      variety: data.variety,
    };
  
    return this.prisma.wine.update({
      where: { id },
      data: updatedData,
    });
  }
  

  async delete(id: string): Promise<void> {
    const existingWine = await this.prisma.wine.findUnique({
      where: { id },
    });

    if (!existingWine) {
      throw new NotFoundException(`Wine with id ${id} not found`);
    }

    await this.prisma.wine.delete({
      where: { id },
    });
  }
}
