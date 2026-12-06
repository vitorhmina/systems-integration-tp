import { Controller, Get, Post, Body, Param, Put, Delete, Query } from '@nestjs/common';
import { WineService } from './wine.service';

@Controller('wine')
export class WineController {
    constructor(private readonly wineService: WineService) {}


    @Post()
    async create(@Body() data: { name: string, points: number, price?: number | string | null, variety: string, province_name: string, country_name: string, taster_name?: string | null, winery_name: string }) {
      return this.wineService.create(data);
    }
  
    @Get(':id')
    async findOne(@Param('id') id: string) {
      return this.wineService.getById(id);
    }

    @Get()
    async findAll(@Query('page') page?: string, @Query('size') size?: string) {
      return this.wineService.findAll(page, size);
    }

    @Put(':id')
    async update(@Param('id') id: string, @Body() data: { name?: string, points?: number, price?: string, variety?: string }) {
      return this.wineService.update(id, data);
    }

    @Delete(':id')
    async delete(@Param('id') id: string) {
      return this.wineService.delete(id);
    }
}
