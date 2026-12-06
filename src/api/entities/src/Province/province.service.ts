import { Injectable, ConflictException, NotFoundException   } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';
import { Page, pageQuery } from '../pagination';

@Injectable()
export class ProvinceService {
  private prisma = new PrismaClient();

  async create(data: { name: string, country_name: string}): Promise<any> {
    const { name, country_name } = data;

    const country = await this.prisma.country.findFirst({
      where: { name: country_name },
    });

    if (!country) {
      throw new NotFoundException(`Country with name ${country_name} not found`);
    }

    // Province names repeat across countries, so a province is unique by name and country
    return this.prisma.province.upsert({
      where: { name_id_country: { name, id_country: country.id } },
      update: {},
      create: { name, country: { connect: { id: country.id } } },
    });
  }


  async getById(id: string): Promise<any | null> {
    const province = await this.prisma.province.findUnique({
      where: { id },
    });

    if (!province) {
      throw new NotFoundException(`Province with id ${id} not found`);
    }

    return province;
  }

  async findAll(page?: string, size?: string): Promise<Page<any>> {
    const q = pageQuery(page, size);
    const [items, total] = await this.prisma.$transaction([
      // Sorted, so every page is the same each time it's asked for
      this.prisma.province.findMany({ skip: q.skip, take: q.take, orderBy: [{ name: 'asc' }, { id: 'asc' }] }),
      this.prisma.province.count(),
    ]);
    return { items, total, page: q.page, size: q.size };
  }

  async update(id: string, data: { name: string, country_name: string }): Promise<any> {
    const { name, country_name } = data;

    const country = await this.prisma.country.findFirst({
      where: { name: country_name },
    });

    if (!country) {
      throw new NotFoundException(`Country with name ${country_name} not found`);
    }

    return this.prisma.province.update({
      where: { id },
      data: {
        name,
        country: { connect: { id: country.id } },
      },
    });
  }

  async delete(id: string): Promise<void> {
    await this.prisma.province.delete({
      where: { id },
    });
  }
}
